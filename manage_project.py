import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# ----- НАСТРОЙКИ -----

# Корень всех проектов (папка, где лежит сам скрипт и projects.code-workspace)
ROOT_DIR = Path(__file__).resolve().parent
WORKSPACE_FILE = ROOT_DIR / "projects.code-workspace"

# Папки, которые не считаем проектами
EXCLUDE_DIRS = {
    "_HELP",
    "ffmpeg",
    ".vscode",
    ".git",
    "__pycache__",
}

# Шаблон настроек VSCode для .vscode/settings.json
VSCODE_SETTINGS_TEMPLATE = {
    # --- Интерпретатор проекта (заполним автоматически) ---
    "python.defaultInterpreterPath": "",
    # -------- ЛИНТИНГ --------
    "python.linting.enabled": True,
    "python.linting.pylintEnabled": True,
    # -------- ТИПЫ --------
    "python.analysis.typeCheckingMode": "basic",
    # -------- ФОРМАТИРОВАНИЕ --------
    "editor.formatOnSave": True,
    "python.formatting.provider": "black",
    # -------- ОБЩЕЕ --------
    "python.analysis.autoImportCompletions": True,
}


# ----- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ -----


def slugify_for_venv(name: str) -> str:
    """
    Преобразует имя проекта sandbox_ds -> sandboxds,
    чтобы получить .venv_sandboxds.
    """
    return "".join(ch for ch in name if ch.isalnum())


def create_vscode_settings(folder: Path, interpreter_path: str | None = None) -> None:
    """
    Создаёт или обновляет .vscode/settings.json в указанной папке.
    Если передан interpreter_path — прописывает его в python.defaultInterpreterPath.
    """
    vscode_dir = folder / ".vscode"
    vscode_dir.mkdir(exist_ok=True)

    settings_path = vscode_dir / "settings.json"

    if settings_path.exists():
        try:
            raw = settings_path.read_text(encoding="utf-8").strip()
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            print(f"[WARN] settings.json в {folder} не JSON, создаю заново")
            data = {}
    else:
        data = {}

    # Заполнить базовый шаблон значениями по умолчанию,
    # не перезатирая уже существующие ключи
    for key, value in VSCODE_SETTINGS_TEMPLATE.items():
        data.setdefault(key, value)

    # Обновить путь к интерпретатору, если он передан
    if interpreter_path:
        # VSCode спокойно понимает прямые слеши
        data["python.defaultInterpreterPath"] = interpreter_path.replace("\\", "/")

    settings_path.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[OK] Обновлён settings.json: {settings_path}")


def create_venv_and_install_requirements(project_dir: Path) -> Path:
    """
    Создаёт виртуальное окружение .venv_<project> и,
    если в проекте есть requirements.txt, ставит из него пакеты.
    Возвращает путь к python.exe внутри venv.
    """
    project_name = project_dir.name
    venv_suffix = slugify_for_venv(project_name)
    venv_dir = project_dir / f".venv_{venv_suffix}"

    if venv_dir.exists():
        print(f"[INFO] Виртуальное окружение уже существует: {venv_dir}")
    else:
        print(f"[RUN] Создаю виртуальное окружение: {venv_dir}")
        subprocess.run(
            [sys.executable, "-m", "venv", str(venv_dir)],
            check=True,
        )
        print("[OK] Виртуальное окружение создано")

    # Путь к python внутри venv (Windows / *nix)
    if os.name == "nt":
        venv_python = venv_dir / "Scripts" / "python.exe"
    else:
        venv_python = venv_dir / "bin" / "python"

    # Обновляем pip
    print("[RUN] Обновляю pip в окружении...")
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
        check=True,
    )

    # Устанавливаем зависимости, если есть requirements.txt
    requirements = project_dir / "requirements.txt"
    if requirements.exists():
        print(f"[RUN] Устанавливаю зависимости из {requirements} ...")
        subprocess.run(
            [str(venv_python), "-m", "pip", "install", "-r", str(requirements)],
            check=True,
        )
        print("\n[OK] Зависимости установлены")
    else:
        print("\n[INFO] requirements.txt не найден, зависимости не устанавливались")

    return venv_python


def find_venv(project_dir: Path) -> tuple[Path | None, Path | None]:
    """
    Ищет виртуальное окружение .venv_* в папке проекта.
    Возвращает (venv_dir, python_in_venv) или (None, None), если не найдено.
    """
    if not project_dir.exists():
        return None, None

    for child in project_dir.iterdir():
        if child.is_dir() and child.name.startswith(".venv"):
            if os.name == "nt":
                python_path = child / "Scripts" / "python.exe"
            else:
                python_path = child / "bin" / "python"
            if python_path.exists():
                return child, python_path

    return None, None


def update_workspace_file(project_dir: Path) -> None:
    """
    Обновляет projects.code-workspace:
      - удаляет записи о несуществующих папках;
      - гарантирует наличие ROOT_DIR;
      - добавляет текущий проект.
    """
    if not WORKSPACE_FILE.exists():
        print(f"[WARN] Файл workspace не найден: {WORKSPACE_FILE}")
        return

    print(f"[RUN] Обновляю workspace: {WORKSPACE_FILE}")

    data = json.loads(WORKSPACE_FILE.read_text(encoding="utf-8"))
    folders = data.get("folders", [])

    updated_folders = []
    removed = []

    # 1) Удаляем записи о несуществующих папках
    for f in folders:
        path_str = f.get("path")
        if not path_str:
            continue

        folder_path = Path(path_str)

        if folder_path.exists():
            updated_folders.append(f)
        else:
            removed.append(path_str)

    for r in removed:
        print(f"[CLEAN] Удалена несуществующая папка из workspace: {r}")

    # 2) Гарантируем наличие корня D:\_projects
    root_path_str = str(ROOT_DIR)
    if not any(f.get("path") == root_path_str for f in updated_folders):
        updated_folders.insert(0, {"path": root_path_str})
        print(f"[OK] Добавлена папка в workspace: {root_path_str}")

    # 3) Добавляем текущий проект
    project_path_str = str(project_dir)
    if not any(f.get("path") == project_path_str for f in updated_folders):
        updated_folders.append({"path": project_path_str})
        print(f"[OK] Добавлена папка в workspace: {project_path_str}")
    else:
        print(f"[INFO] Папка уже есть в workspace: {project_path_str}")

    data["folders"] = updated_folders

    WORKSPACE_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("[OK] workspace обновлён")


def rebuild_workspace() -> None:
    """
    Полная пересборка workspace и настроек:
      - пересоздаёт projects.code-workspace с нуля;
      - пересоздаёт .vscode/settings.json в корне и во всех проектах;
      - для проектов, где есть .venv_*, прописывает python.defaultInterpreterPath.
    НИЧЕГО не делает с виртуальными окружениями и кодом.
    """
    print("[RUN] Полная пересборка workspace и настроек...")

    # Все папки, которые считаем проектами
    project_dirs = []
    for p in ROOT_DIR.iterdir():
        if not p.is_dir():
            continue
        if p.name in EXCLUDE_DIRS:
            continue
        if p.name.startswith(".venv"):
            continue
        project_dirs.append(p)

    project_dirs = sorted(project_dirs, key=lambda x: x.name.lower())

    # 1) Пересоздаём settings для корня
    create_vscode_settings(ROOT_DIR, interpreter_path=None)

    # 2) Пересоздаём settings для каждого проекта
    for proj in project_dirs:
        venv_dir, venv_python = find_venv(proj)
        if venv_python:
            print(f"[INFO] Найдено venv для {proj.name}: {venv_dir}")
            create_vscode_settings(proj, interpreter_path=str(venv_python))
        else:
            print(
                f"[INFO] venv не найден для проекта {proj.name}, прописываю шаблон без интерпретатора"
            )
            create_vscode_settings(proj, interpreter_path=None)

    # 3) Пересоздаём projects.code-workspace с нуля
    folders = [{"path": str(ROOT_DIR)}]
    for proj in project_dirs:
        folders.append({"path": str(proj)})

    workspace_data = {
        "folders": folders,
        "settings": {"security.workspace.trust.enabled": False},
    }

    WORKSPACE_FILE.write_text(
        json.dumps(workspace_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("[OK] workspace пересобран с нуля")
    print(f"[INFO] Всего проектов: {len(project_dirs)}")


def run_venv(env_spec: str) -> None:
    """
    Запускает новое окно PowerShell с активированным виртуальным окружением.
    Формат env_spec: 'project/.venv_name', например: sandbox_ds/.venv_sandboxds
    При запуске:
      - активирует окружение
      - выводит версии python и pip
      - обновляет pip
      - снова выводит версию pip
    Ничего не меняет в коде проекта и настройках VSCode.
    """
    raw = env_spec.replace("\\", "/")
    parts = raw.split("/")

    if len(parts) != 2:
        print(
            "[ERR] Неверный формат. Используй: project/.venv_name, например sandbox_ds/.venv_sandboxds"
        )
        return

    project_name, venv_name = parts
    project_dir = ROOT_DIR / project_name
    venv_dir = project_dir / venv_name

    if not project_dir.exists():
        print(f"[ERR] Папка проекта не найдена: {project_dir}")
        return

    if not venv_dir.exists():
        print(f"[ERR] Папка окружения не найдена: {venv_dir}")
        return

    if os.name == "nt":
        activate_ps1 = venv_dir / "Scripts" / "Activate.ps1"
        if not activate_ps1.exists():
            print(f"[ERR] Не найден Activate.ps1: {activate_ps1}")
            return

        # Команды, которые выполнятся в новом окне PowerShell
        pwsh_commands = [
            f"Set-Location '{project_dir}'",
            f".\\{venv_name}\\Scripts\\Activate.ps1",
            "python --version",
            "python -m pip --version",
            "python -m pip install --upgrade pip",
            "python -m pip --version",
        ]
        full_command = "; ".join(pwsh_commands)

        cmd = [
            "pwsh",
            "-NoExit",
            "-Command",
            full_command,
        ]

        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)

        print(
            f"[RUN] Открываю новое окно PowerShell для проекта {project_name} с окружением {venv_name}..."
        )
        subprocess.Popen(cmd, creationflags=creationflags)
    else:
        # На *nix: открыть новый bash с активированным venv и выводом версий
        bash_cmd = (
            f"cd '{project_dir}' && "
            f"source ./{venv_name}/bin/activate && "
            "python --version && "
            "python -m pip --version && "
            "python -m pip install --upgrade pip && "
            "python -m pip --version && "
            "exec bash"
        )
        print(f"[RUN] Запускаю bash с активированным окружением для {project_name}...")
        subprocess.Popen(["bash", "-c", bash_cmd])


# ----- ОСНОВНАЯ ЛОГИКА -----


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Управление проектами в D:\\_projects: "
            "создание проекта, venv, настройки VSCode, rebuild workspace, запуск venv."
        )
    )

    parser.add_argument(
        "-n",
        "--new",
        dest="new_project",
        metavar="PROJECT",
        help="Создать/обновить проект в D:\\_projects (папка, venv, настройки, workspace). Пример: -n sandbox_ds2",
    )
    parser.add_argument(
        "-r",
        "--rebuild-workspace",
        action="store_true",
        help="Полностью пересобрать projects.code-workspace и .vscode/settings.json для всех проектов",
    )
    parser.add_argument(
        "-v",
        "--run-venv",
        metavar="PROJECT/VENV",
        help="Запустить новое окно PowerShell с активированным venv. Пример: -v sandbox_ds/.venv_sandboxds",
    )

    args = parser.parse_args()

    # Контроль: должен быть выбран ровно один режим
    modes = (
        int(bool(args.new_project))
        + int(args.rebuild_workspace)
        + int(bool(args.run_venv))
    )
    if modes == 0:
        print(
            "Не выбран режим работы.\n"
            "Используй один из вариантов:\n"
            "  -n PROJECT / --new PROJECT          создать/обновить проект\n"
            "  -r / --rebuild-workspace            пересобрать workspace\n"
            "  -v PROJECT/VENV / --run-venv ...    запустить venv\n"
        )
        return
    if modes > 1:
        print(
            "[ERR] Одновременно указано несколько режимов. Выбери только один из: --new, --rebuild-workspace, --run-venv."
        )
        return

    # Режим: запуск виртуального окружения в новом окне PowerShell
    if args.run_venv:
        run_venv(args.run_venv)
        return

    # Режим: полный rebuild workspace / настроек
    if args.rebuild_workspace:
        rebuild_workspace()
        return

    # Режим: создание/обновление проекта
    if args.new_project:
        project_name = args.new_project
        project_dir = ROOT_DIR / project_name

        if not project_dir.exists():
            print(f"[RUN] Создаю папку проекта: {project_dir}")
            project_dir.mkdir(parents=True)
        else:
            print(f"[INFO] Папка проекта уже существует: {project_dir}")

        # 1) Общие настройки для D:\_projects (без привязки к какому-либо интерпретатору)
        create_vscode_settings(ROOT_DIR)

        # 2) Виртуальное окружение + requirements (возвращаем путь к python из venv)
        venv_python = create_venv_and_install_requirements(project_dir)

        # 3) Локальные настройки для самого проекта с правильным интерпретатором
        create_vscode_settings(project_dir, interpreter_path=str(venv_python))

        # 4) Обновить workspace: почистить мёртвые пути + добавить текущий проект
        update_workspace_file(project_dir)

        print("\nГотово ✅")
        # return


if __name__ == "__main__":
    main()
