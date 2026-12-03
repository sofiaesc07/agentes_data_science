"""Capturas de la interfaz React en ejecución (backend sirviendo frontend/dist).

Uso:  py -m uvicorn src.api.main:app --port 8000   (con la base demo)  y luego
      py scripts/capture_web.py http://localhost:8000
Requiere playwright + chromium. Las capturas muestran solicitudes FICTICIAS.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
OUT = Path(__file__).resolve().parent.parent / "evidence" / "screenshots"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script("localStorage.setItem('dsaw-user','Sofía Escobar'); if(!localStorage.getItem('theme')) localStorage.setItem('theme','light');")
        page = ctx.new_page()
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.on("pageerror", lambda e: errors.append(str(e)))

        def shot(path: str, name: str, wait: int = 1500, full: bool = True):
            page.goto(URL + path)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(wait)
            page.screenshot(path=OUT / name, full_page=full)

        shot("/", "01_dashboard.png")
        projects = json.loads(page.evaluate("fetch('/api/projects').then(r=>r.text())"))
        sol03 = next(x for x in projects if x["case_id"] == "REQ-1045")
        shot("/proyectos", "02_proyectos.png")
        shot(f"/proyectos/{sol03['id']}", "03_proyecto_ficha.png")
        shot("/tablero", "04_tablero_kanban.png", full=False)
        # Drag & drop real: primera tarjeta de "Pendiente" → "En progreso"
        src = page.locator("div.cursor-grab").first
        title = src.locator("p").first.inner_text()
        cols = page.locator("div.min-h-\\[420px\\]")
        sb, tb = src.bounding_box(), cols.nth(1).bounding_box()
        page.mouse.move(sb["x"] + 20, sb["y"] + 20)
        page.mouse.down()
        page.mouse.move(sb["x"] + 40, sb["y"] + 40, steps=5)
        page.mouse.move(tb["x"] + tb["width"] / 2, tb["y"] + 80, steps=15)
        page.mouse.up()
        page.wait_for_timeout(2000)
        page.screenshot(path=OUT / "05_kanban_drag_persistido.png", full_page=False)
        tasks = json.loads(page.evaluate("fetch('/api/tasks').then(r=>r.text())"))
        moved = next(t for t in tasks if t["title"] == title)
        print("Drag&drop:", title[:50], "→ estado en BD:", moved["status"])
        page.locator("div.cursor-grab").first.click()
        page.wait_for_timeout(1500)
        page.screenshot(path=OUT / "06_detalle_tarea.png", full_page=False)
        shot("/agentes", "07_agentes.png")
        page.get_by_placeholder("Escriba la solicitud…").fill("Marca todas las tareas como completadas")
        page.get_by_role("button", name="Enviar").click()
        page.wait_for_timeout(1500)
        page.screenshot(path=OUT / "08_agente_rechazo.png", full_page=True)
        shot("/agentes?tab=aprobaciones", "09_aprobaciones.png")
        shot("/agentes?tab=gobernanza", "10_gobernanza_agente4.png")
        shot("/calendario", "11_calendario.png")
        shot("/reportes", "12_reportes.png")
        shot("/bitacora", "13_bitacora.png")
        page.evaluate("localStorage.setItem('theme','dark')")
        shot("/", "14_dashboard_oscuro.png")
        shot("/tablero", "15_tablero_oscuro.png", full=False)
        mob = ctx.new_page()
        mob.set_viewport_size({"width": 390, "height": 844})
        mob.goto(URL + "/")
        mob.wait_for_load_state("networkidle")
        mob.wait_for_timeout(1200)
        mob.screenshot(path=OUT / "16_movil.png", full_page=False)
        b.close()
    print(f"Capturas en {OUT}")
    print("Errores de consola:", errors or "ninguno")


if __name__ == "__main__":
    main()
