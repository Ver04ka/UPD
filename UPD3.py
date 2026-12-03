import os
import re
import struct
import sys
import time
import zlib

# Формат бинарного заголовка:
# CRC32 (4 байта), Timestamp (8 байт), Key Size (4 байта), Value Size (4 байта)
HEADER_FORMAT = "!I Q I i"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
TOMBSTONE_SIZE = -1


class BitCask:

    def __init__(self, data_dir="my_cask_db", max_file_size=512):
        self.data_dir = data_dir
        self.max_file_size = max_file_size
        self.keydir = (
            {}
        )  # Хэш-таблица в RAM: key -> (file_id, val_offset, val_sz, timestamp)
        self.active_file_id = 1
        self.write_file = None
        self.is_closed = False

        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)

        self._recover_and_init()

    def _file_path(self, file_id: int) -> str:
        return os.path.join(self.data_dir, f"{file_id:05d}.data")

    def _recover_and_init(self):
        """Восстановление индекса keydir из существующих файлов."""
        existing_files = sorted(
            [
                int(f.split(".")[0])
                for f in os.listdir(self.data_dir)
                if f.endswith(".data")
            ]
        )

        if not existing_files:
            self.active_file_id = 1
        else:
            self.active_file_id = existing_files[-1]
            for fid in existing_files:
                self._build_keydir_from_file(fid)

        self.write_file = open(self._file_path(self.active_file_id), "a+b")

    def _build_keydir_from_file(self, file_id: int):
        filepath = self._file_path(file_id)
        with open(filepath, "rb") as f:
            while True:
                header_bytes = f.read(HEADER_SIZE)
                if len(header_bytes) < HEADER_SIZE:
                    break

                crc, ts, ksz, vsz = struct.unpack(HEADER_FORMAT, header_bytes)
                key = f.read(ksz).decode("utf-8")

                if vsz == TOMBSTONE_SIZE:
                    self.keydir.pop(key, None)
                else:
                    val_offset = f.tell()
                    f.seek(vsz, os.SEEK_CUR)
                    self.keydir[key] = (file_id, val_offset, vsz, ts)

    def _check_rotate(self):
        """Ротация файла при превышении лимита размера."""
        if (
            self.write_file
            and self.write_file.tell() >= self.max_file_size
        ):
            self.write_file.flush()
            self.write_file.close()
            self.active_file_id += 1
            self.write_file = open(self._file_path(self.active_file_id), "a+b")

    def put(self, key: str, value: str):
        """Добавление/обновление значения ключа (Append-Only)."""
        if self.is_closed:
            raise RuntimeError("Хранилище закрыто!")

        self._check_rotate()

        key_bytes = key.encode("utf-8")
        val_bytes = value.encode("utf-8")
        ksz = len(key_bytes)
        vsz = len(val_bytes)
        ts = int(time.time() * 1000)

        data_to_checksum = (
            struct.pack("!Q I i", ts, ksz, vsz) + key_bytes + val_bytes
        )
        crc = zlib.crc32(data_to_checksum)
        header = struct.pack(HEADER_FORMAT, crc, ts, ksz, vsz)

        self.write_file.write(header)
        self.write_file.write(key_bytes)
        val_offset = self.write_file.tell()
        self.write_file.write(val_bytes)
        self.write_file.flush()

        self.keydir[key] = (self.active_file_id, val_offset, vsz, ts)

    def get(self, key: str):
        """Чтение значения ключа (1 чтение с диска)."""
        if key not in self.keydir:
            return None

        file_id, val_offset, val_sz, _ = self.keydir[key]
        filepath = self._file_path(file_id)

        with open(filepath, "rb") as f:
            f.seek(val_offset)
            return f.read(val_sz).decode("utf-8")

    def delete(self, key: str):
        """Удаление через Tombstone (переопределение без физического стирания)."""
        if self.is_closed:
            raise RuntimeError("Хранилище закрыто!")

        if key not in self.keydir:
            return False

        self._check_rotate()

        key_bytes = key.encode("utf-8")
        ksz = len(key_bytes)
        vsz = TOMBSTONE_SIZE
        ts = int(time.time() * 1000)

        data_to_checksum = struct.pack("!Q I i", ts, ksz, vsz) + key_bytes
        crc = zlib.crc32(data_to_checksum)
        header = struct.pack(HEADER_FORMAT, crc, ts, ksz, vsz)

        self.write_file.write(header)
        self.write_file.write(key_bytes)
        self.write_file.flush()

        del self.keydir[key]
        return True

    def close(self):
        """Закрытие со слиянием (merge) всех файлов в один."""
        if self.is_closed:
            return

        if self.write_file:
            self.write_file.flush()
            self.write_file.close()

        print("[BitCask] Слияние файлов хранилища...")

        merged_file_path = os.path.join(self.data_dir, "merge_temp.tmp")
        new_keydir = {}

        with open(merged_file_path, "wb") as mf:
            for key, (old_fid, val_offset, val_sz, ts) in self.keydir.items():
                with open(self._file_path(old_fid), "rb") as old_f:
                    old_f.seek(val_offset)
                    val_bytes = old_f.read(val_sz)

                key_bytes = key.encode("utf-8")
                ksz = len(key_bytes)

                data_to_checksum = (
                    struct.pack("!Q I i", ts, ksz, val_sz)
                    + key_bytes
                    + val_bytes
                )
                crc = zlib.crc32(data_to_checksum)
                header = struct.pack(HEADER_FORMAT, crc, ts, ksz, val_sz)

                mf.write(header)
                mf.write(key_bytes)
                new_val_offset = mf.tell()
                mf.write(val_bytes)

                new_keydir[key] = (1, new_val_offset, val_sz, ts)

        # Удаление старых сегментов
        all_data_files = [
            os.path.join(self.data_dir, f)
            for f in os.listdir(self.data_dir)
            if f.endswith(".data")
        ]
        for fpath in all_data_files:
            os.remove(fpath)

        final_single_file = self._file_path(1)
        os.rename(merged_file_path, final_single_file)

        self.keydir = new_keydir
        self.active_file_id = 1
        self.is_closed = True
        print(f"[BitCask] Все актуальные данные объединены в {final_single_file}")


def parse_command(line: str):
    """
    Разбирает строку и правильно выделяет параметры:
    - в треугольных скобках: <jr 1 t>
    - в кавычках: "jr 1 t"
    - или обычные слова
    """
    pattern = r"<([^>]+)>|\"([^\"]+)\"|'([^']+)'|(\S+)"
    matches = re.findall(pattern, line)
    tokens = []
    for m in matches:
        tokens.append(m[0] or m[1] or m[2] or m[3])
    return tokens


def interactive_cli():
    cask = BitCask(data_dir="my_cask_db", max_file_size=512)
    print("=" * 55)
    print("Хранилище BitCask запущено.")
    print("Команды:")
    print("  put <ключ> <значение>  - Сохранить пару ключ-значение")
    print("  get <ключ>             - Получить значение")
    print("  del <ключ>             - Удалить ключ")
    print("  keys                  - Список всех сохраненных ключей")
    print("  exit                  - Слияние файлов и выход")
    print("=" * 55)

    while True:
        try:
            line = input("bitcask> ").strip()
            if not line:
                continue

            parts = parse_command(line)
            if not parts:
                continue

            cmd = parts[0].lower()

            if cmd == "exit":
                cask.close()
                print("Работа завершена.")
                break
            elif cmd == "put" and len(parts) >= 3:
                key = parts[1]
                val = (
                    parts[2] if len(parts) == 3 else " ".join(parts[2:])
                )
                cask.put(key, val)
                print("OK")
            elif cmd == "get" and len(parts) == 2:
                val = cask.get(parts[1])
                print(val if val is not None else "(nil - ключ не найден)")
            elif cmd == "del" and len(parts) == 2:
                success = cask.delete(parts[1])
                print("OK (удален)" if success else "(nil - ключ не найден)")
            elif cmd == "keys":
                print(list(cask.keydir.keys()))
            else:
                print("Ошибка: неверная команда или недостаточно параметров.")
        except (KeyboardInterrupt, EOFError):
            cask.close()
            break


if __name__ == "__main__":
    interactive_cli()
