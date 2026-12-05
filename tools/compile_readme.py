from dataclasses import dataclass, asdict
import hashlib
from io import BufferedReader
from pathlib import Path
import json

TOOLS_DIR = Path(__file__).parent
BASE_DIR = TOOLS_DIR.parent
DATA_PATH = TOOLS_DIR / "compile_readme-prev_run_data.json"
TEMPLATE_PATH = TOOLS_DIR / "compile_readme-template.txt"

README_PATH = BASE_DIR / "README.md"
EN_README_PATH = BASE_DIR / "README-en.md"
RU_README_PATH = BASE_DIR / "README-ru.md"


@dataclass
class Checksumms:
	en_checksum: str
	ru_checksum: str

@dataclass
class ReadmesContent:
	en: str
	ru: str

def _load_prev_checksumms() -> Checksumms | None:
	if not DATA_PATH.exists():
		return None

	with open(DATA_PATH, mode="r") as f:
		raw = json.load(f)

	if not isinstance(raw, dict):
		return None

	try:
		return Checksumms(**raw)
	except TypeError:
		print("warning: prev checksumms is invalid")
	return None

def _save_curr_checksums(checksumms: Checksumms):
	with open(DATA_PATH, mode="w") as f:
		json.dump(asdict(checksumms), f, indent=4)

def _load_readmes_content() -> ReadmesContent:
	if en_not_exists := not EN_README_PATH.exists():
		print(f"error: {EN_README_PATH.relative_to(BASE_DIR)} does not exists")
	if ru_not_exists := not RU_README_PATH.exists():
		print(f"error: {RU_README_PATH.relative_to(BASE_DIR)} does not exists")
	if en_not_exists or ru_not_exists:
		exit(1)

	# skip # Django Admin Registrar header
	def skip_main_header(file: BufferedReader):
		first_line = file.readline().decode()
		assert first_line.strip() == "# Django Admin Registrar"

	# i don't known why, but UnicodeDecodeError raises on r/rt modes
	with open(EN_README_PATH, mode="rb") as file:
		skip_main_header(file)
		en_content = file.read().decode()
	with open(RU_README_PATH, mode="rb") as file:
		skip_main_header(file)
		ru_content = file.read().decode()

	return ReadmesContent(
		en=en_content,
		ru=ru_content,
	)

def _get_checksums(readmes: ReadmesContent) -> Checksumms:
	def _get_hash(content: str) -> str:
		return hashlib.md5(content.encode(), usedforsecurity=False).hexdigest()

	return Checksumms(
		en_checksum=_get_hash(readmes.en),
		ru_checksum=_get_hash(readmes.ru),
	)

def main():
	if not TEMPLATE_PATH.exists():
		print(f"error: {TEMPLATE_PATH.relative_to(BASE_DIR)} does not exists.")
		exit(1)

	with open(TEMPLATE_PATH, mode="rb") as file:
		template = file.read().decode()

	curr_content = _load_readmes_content()
	curr_checksumms = _get_checksums(curr_content)
	prev_checksumms = _load_prev_checksumms()

	if prev_checksumms:
		en_was_changed = curr_checksumms.en_checksum != curr_checksumms.en_checksum
		ru_was_changed = prev_checksumms.ru_checksum != prev_checksumms.ru_checksum
		if en_was_changed != ru_was_changed:
			if en_was_changed:
				print("warning: En was changed, ru not.")
			else:
				print("warning: Ru was changed, en not.")
			print("Do you forget update it?")

			answer = input("Continue? y/n >>> ")
			if answer.strip().lower() not in {"y", "yes"}:
				print("Exiting.")
				exit(0)

	_save_curr_checksums(curr_checksumms)

	context = {
		'en_content': curr_content.en,
		'ru_content': curr_content.ru,
	}
	compiled = template.format(**context)

	with open(README_PATH, mode="wb") as file:
		file.write(compiled.encode())

if __name__ == "__main__":
	main()
