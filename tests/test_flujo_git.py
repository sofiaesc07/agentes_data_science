"""Reglas de "Flujo de Git" en CLAUDE.md, tal como las revisan el hook commit-msg y CI."""

import pytest

from flujo_git import problema_de_la_rama, problema_del_asunto


@pytest.mark.parametrize(
    "asunto",
    [
        "feat: calcular el descuento por escala",
        "fix: aceptar fechas con segundos",
        "chore(deps): bump ruff from 0.17.6 to 0.17.7",
        "ci: fijar las acciones a un SHA",
        "Merge pull request #2 from AudrickVeliz/feat/motor-reglas-politicas",
        "Merge branch 'main' into feat/armar-pedido",
    ],
)
def test_flujo_asuntos_validos(asunto):
    assert problema_del_asunto(asunto) is None


@pytest.mark.parametrize(
    ("asunto", "motivo"),
    [
        ("Calcular el descuento", "tipo: descripción"),
        ("feature: calcular el descuento", "tipo: descripción"),
        ("feat:calcular el descuento", "tipo: descripción"),
        ("feat: calcular el descuento.", "punto"),
        ("fixup! feat: calcular el descuento", "provisional"),
        ("WIP avance", "provisional"),
        ("feat: " + "x" * 67, "73 caracteres"),
    ],
)
def test_flujo_asuntos_invalidos(asunto, motivo):
    assert motivo in problema_del_asunto(asunto)


@pytest.mark.parametrize("rama", ["feat/armar-pedido", "ci/pipeline-completo", "docs/readme"])
def test_flujo_ramas_validas(rama):
    assert problema_de_la_rama(rama) is None


@pytest.mark.parametrize("rama", ["main", "feature/x", "feat/Armar_Pedido", "feat/", "pedido"])
def test_flujo_ramas_invalidas(rama):
    assert problema_de_la_rama(rama) is not None


# ---- Línea de comandos: lo que ejecutan el hook commit-msg y CI


def _correr(monkeypatch, *argumentos):
    import flujo_git

    monkeypatch.setattr("sys.argv", ["flujo_git.py", *argumentos])
    return flujo_git.main()


def test_flujo_cli_mensaje(tmp_path, monkeypatch):
    bueno, malo = tmp_path / "bueno.txt", tmp_path / "malo.txt"
    bueno.write_text("docs: explicar el flujo\n\ncuerpo libre\n", encoding="utf-8")
    malo.write_text("Explicar el flujo.\n", encoding="utf-8")
    assert _correr(monkeypatch, "--mensaje", str(bueno)) == 0
    assert _correr(monkeypatch, "--mensaje", str(malo)) == 1


def test_flujo_cli_rama(monkeypatch):
    assert _correr(monkeypatch, "--rama", "ci/flujo") == 0
    assert _correr(monkeypatch, "--rama", "main") == 1


def _repo(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.chdir(tmp_path)
    for comando in (
        ["git", "init", "-q", "-b", "trabajo"],
        ["git", "config", "user.email", "prueba@example.com"],
        ["git", "config", "user.name", "Prueba"],
        ["git", "config", "core.autocrlf", "false"],
        ["git", "config", "core.longpaths", "true"],
        ["git", "config", "core.hooksPath", "sin-hooks"],
    ):
        subprocess.run(comando, check=True)  # noqa: S603 - comandos fijos de la prueba
    return subprocess


def test_flujo_cli_rango_y_finales(tmp_path, monkeypatch):
    sp = _repo(tmp_path, monkeypatch)
    (tmp_path / "a.txt").write_bytes(b"linea\n")
    sp.run(["git", "add", "a.txt"], check=True)
    sp.run(["git", "commit", "-q", "-m", "chore: primero"], check=True)
    (tmp_path / "b.txt").write_bytes(b"linea\r\n")
    sp.run(["git", "add", "b.txt"], check=True)
    sp.run(["git", "commit", "-q", "-m", "Segundo commit."], check=True)
    assert _correr(monkeypatch, "--rango", "HEAD~1..HEAD") == 1
    assert _correr(monkeypatch, "--rango", "HEAD~1..HEAD~1") == 0
    assert _correr(monkeypatch, "--finales-de-linea") == 1
