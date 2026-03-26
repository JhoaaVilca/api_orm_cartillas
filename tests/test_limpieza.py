"""Tests para la limpieza automatica de uploads/debug/."""

import time
from pathlib import Path

import pytest

from zipdetector.api.imagen_revision import limpiar_debug_antiguos
from zipdetector.configuracion import RUTA_UPLOADS_DEBUG


@pytest.fixture()
def dir_debug_temporal(tmp_path):
    """Crea un directorio debug temporal con archivos de distintas antigüedades."""
    import zipdetector.api.imagen_revision as mod
    original = mod.RUTA_UPLOADS_DEBUG

    debug_dir = tmp_path / "debug"
    debug_dir.mkdir()
    mod.RUTA_UPLOADS_DEBUG = debug_dir

    reciente = debug_dir / "30_20260326_120000.png"
    reciente.write_bytes(b"reciente")

    viejo = debug_dir / "30_20260101_120000.png"
    viejo.write_bytes(b"viejo")
    antiguo_ts = time.time() - 30 * 86400
    import os
    os.utime(viejo, (antiguo_ts, antiguo_ts))

    yield debug_dir, reciente, viejo

    mod.RUTA_UPLOADS_DEBUG = original


class TestLimpiezaDebug:

    def test_elimina_archivos_viejos(self, dir_debug_temporal):
        debug_dir, reciente, viejo = dir_debug_temporal
        eliminados = limpiar_debug_antiguos(dias=14)
        assert eliminados == 1
        assert reciente.is_file()
        assert not viejo.is_file()

    def test_mantiene_archivos_recientes(self, dir_debug_temporal):
        debug_dir, reciente, viejo = dir_debug_temporal
        eliminados = limpiar_debug_antiguos(dias=60)
        assert eliminados == 0
        assert reciente.is_file()
        assert viejo.is_file()

    def test_directorio_vacio_no_falla(self, tmp_path):
        import zipdetector.api.imagen_revision as mod
        original = mod.RUTA_UPLOADS_DEBUG

        vacio = tmp_path / "vacio"
        vacio.mkdir()
        mod.RUTA_UPLOADS_DEBUG = vacio

        assert limpiar_debug_antiguos(dias=1) == 0

        mod.RUTA_UPLOADS_DEBUG = original

    def test_directorio_inexistente_no_falla(self, tmp_path):
        import zipdetector.api.imagen_revision as mod
        original = mod.RUTA_UPLOADS_DEBUG

        mod.RUTA_UPLOADS_DEBUG = tmp_path / "no_existe"
        assert limpiar_debug_antiguos(dias=1) == 0

        mod.RUTA_UPLOADS_DEBUG = original
