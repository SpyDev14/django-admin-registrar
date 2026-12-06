from dataclasses import dataclass
from pathlib import Path
from io import BufferedReader


TOOLS_DIR = Path(__file__).parent
BASE_DIR = TOOLS_DIR.parent

README_PATH = BASE_DIR / "README.md"
EN_README_PATH = BASE_DIR / "README-en.md"
RU_README_PATH = BASE_DIR / "README-ru.md"

TEMPLATE = """
# Django Admin Registrar
> [!note]
> Has russian-localed README: [README-ru.md](https://github.com/SpyDev14/django-admin-registrar/blob/master/README-ru.md)

{en_content}
""".lstrip()

@dataclass
class ReadmesContent:
	en: str
	ru: str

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
		en=en_content.strip(),
		ru=ru_content.strip(),
	)

def main():
	curr_content = _load_readmes_content()

	context = {
		'en_content': curr_content.en,
		'ru_content': curr_content.ru,
	}
	compiled = TEMPLATE.format(**context)

	with open(README_PATH, mode="wb") as file:
		file.write(compiled.encode())

if __name__ == "__main__":
	main()
