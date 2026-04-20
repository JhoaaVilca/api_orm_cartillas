"""
Procesa una única imagen de cartilla OMR reutilizando plantilla y config del árbol de carpetas.
"""

from __future__ import annotations

import hashlib
import tempfile
from copy import deepcopy
from csv import QUOTE_NONNUMERIC
from pathlib import Path

import cv2
import pandas as pd
from dotmap import DotMap

from src.constants.common import CONFIG_FILENAME, EVALUATION_FILENAME, TEMPLATE_FILENAME
from src.defaults import CONFIG_DEFAULTS
from src.evaluation import EvaluationConfig, evaluate_concatenated_response
from src.template import Template
from src.utils.file import Paths, setup_dirs_for_paths, setup_outputs_for_template
from src.utils.parsing import get_concatenated_response, open_config_with_defaults
from src.validators.quality import evaluar_calidad


def _clone_config_defaults() -> DotMap:
    return DotMap(deepcopy(CONFIG_DEFAULTS.toDict()), _dynamic=False)


def find_template_workspace(start_dir: Path, max_up: int = 32) -> Path | None:
    current = Path(start_dir).resolve()
    for _ in range(max_up):
        if (current / TEMPLATE_FILENAME).is_file():
            return current
        if current.parent == current:
            break
        current = current.parent
    return None


def resolve_tuning_config(workspace: Path, image_parent: Path) -> DotMap:
    workspace = workspace.resolve()
    image_parent = Path(image_parent).resolve()
    try:
        rel_parts = image_parent.relative_to(workspace).parts
    except ValueError:
        rel_parts = ()

    chain = [workspace]
    cursor = workspace
    for part in rel_parts:
        cursor = cursor / part
        chain.append(cursor)

    tuning_config: DotMap = CONFIG_DEFAULTS
    for directory in chain:
        cfg = directory / CONFIG_FILENAME
        if cfg.is_file():
            tuning_config = open_config_with_defaults(cfg)

    if tuning_config is CONFIG_DEFAULTS:
        tuning_config = _clone_config_defaults()

    tuning_config.outputs.show_image_level = 0
    tuning_config.outputs.save_image_level = 0
    return tuning_config


def detect_answers_from_image(
    image_path: Path | str,
    output_root: Path | str | None = None,
    template_workspace: Path | str | None = None,
) -> dict:
    """
    Devuelve un dict con:
      ok, workspace, answers, score, multi_marked, error,
      had_evaluation, output_dir, output_columns_order

    template_workspace: carpeta que contiene template.json (y omr_marker.jpg si aplica).
      Si es None, se busca subiendo desde la carpeta de la imagen.
    """
    image_path = Path(image_path).resolve()
    base_error = {
        "ok": False,
        "workspace": None,
        "answers": None,
        "score": None,
        "multi_marked": None,
        "error": None,
        "had_evaluation": False,
        "output_dir": None,
        "output_columns_order": [],
    }

    if not image_path.is_file():
        base_error["error"] = f"No existe el archivo: {image_path}"
        return base_error

    leaf_dir = image_path.parent
    if template_workspace is not None:
        workspace = Path(template_workspace).resolve()
        if not (workspace / TEMPLATE_FILENAME).is_file():
            base_error["error"] = (
                f"No existe template.json en la carpeta indicada:\n{workspace}"
            )
            return base_error
    else:
        workspace = find_template_workspace(leaf_dir)
        if workspace is None:
            base_error["error"] = (
                "No se encontró template.json en esta carpeta ni en las carpetas superiores."
            )
            return base_error

    tuning_config = resolve_tuning_config(workspace, leaf_dir)
    template = Template(workspace / TEMPLATE_FILENAME, tuning_config)

    evaluation_config = None
    eval_path = leaf_dir / EVALUATION_FILENAME
    if eval_path.is_file():
        evaluation_config = EvaluationConfig(
            leaf_dir, eval_path, template, tuning_config
        )

    if output_root is not None:
        output_root_path = Path(output_root)
        workspace_res = workspace.resolve()
        leaf_res = leaf_dir.resolve()
        try:
            rel = leaf_res.relative_to(workspace_res)
            out_dir = output_root_path / rel
        except ValueError:
            digest = hashlib.sha1(str(leaf_res).encode("utf-8")).hexdigest()[:12]
            safe = "".join(
                c if c.isalnum() or c in "._-" else "_" for c in leaf_res.name
            )[:64]
            out_dir = output_root_path / "_externo" / f"{safe}_{digest}"
    else:
        out_dir = Path(tempfile.mkdtemp(prefix="omr_single_"))

    paths = Paths(out_dir)
    setup_dirs_for_paths(paths)
    outputs_namespace = setup_outputs_for_template(paths, template)

    file_name = image_path.name
    file_id = str(file_name)

    in_omr = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if in_omr is None:
        return {
            "ok": False,
            "workspace": workspace,
            "answers": None,
            "score": None,
            "multi_marked": None,
            "error": "No se pudo leer la imagen (formato no soportado o archivo dañado).",
            "had_evaluation": False,
            "output_dir": out_dir,
            "output_columns_order": list(template.output_columns),
        }

    # ── Upscale automático si la imagen es muy pequeña ──
    MIN_LADO_OBJETIVO = 600
    h_orig, w_orig = in_omr.shape[:2]
    lado_menor = min(h_orig, w_orig)
    if lado_menor < MIN_LADO_OBJETIVO:
        factor = MIN_LADO_OBJETIVO / lado_menor
        in_omr = cv2.resize(
            in_omr,
            (int(w_orig * factor), int(h_orig * factor)),
            interpolation=cv2.INTER_CUBIC,
        )

    # ── Validación de calidad de imagen ──
    calidad = evaluar_calidad(in_omr)
    if not calidad.es_aceptable:
        return {
            "ok": False,
            "workspace": workspace,
            "answers": None,
            "score": None,
            "multi_marked": None,
            "error": calidad.error_bloqueante,
            "calidad_imagen": calidad.to_dict(),
            "had_evaluation": False,
            "output_dir": out_dir,
            "output_columns_order": list(template.output_columns),
        }

    template.image_instance_ops.reset_all_save_img()
    template.image_instance_ops.append_save_img(1, in_omr)
    in_omr = template.image_instance_ops.apply_preprocessors(
        str(image_path), in_omr, template
    )

    # ── Extraer calidad de alineación si hubo FeatureBasedAlignment ──
    alignment_quality = None
    for pre_processor in template.pre_processors:
        if hasattr(pre_processor, 'alignment_quality') and pre_processor.alignment_quality is not None:
            alignment_quality = pre_processor.alignment_quality
            break

    if in_omr is None:
        return {
            "ok": False,
            "workspace": workspace,
            "answers": None,
            "score": None,
            "multi_marked": None,
            "error": (
                "Falló el preprocesado (recorte o marcadores). Comprueba la foto y que "
                "omr_marker.jpg y template.json correspondan a esta cartilla."
            ),
            "had_evaluation": False,
            "output_dir": out_dir,
            "output_columns_order": list(template.output_columns),
        }

    save_dir = paths.save_marked_dir
    (
        response_dict,
        _final_marked,
        multi_marked,
        _,
    ) = template.image_instance_ops.read_omr_response(
        template, image=in_omr, name=file_id, save_dir=save_dir
    )

    omr_response = get_concatenated_response(response_dict, template)
    if isinstance(response_dict, dict) and "_debug_positions" in response_dict:
        omr_response["_debug_positions"] = response_dict["_debug_positions"]

    debug_positions = None
    if isinstance(response_dict, dict) and "_debug_positions" in response_dict:
        debug_positions = response_dict["_debug_positions"]
    elif isinstance(omr_response, dict) and "_debug_positions" in omr_response:
        debug_positions = omr_response["_debug_positions"]

    score = 0.0
    if evaluation_config is not None:
        score = evaluate_concatenated_response(
            omr_response,
            evaluation_config,
            image_path,
            paths.evaluation_dir,
        )

    resp_array = [omr_response[k] for k in template.output_columns]
    new_file_path = save_dir / file_id
    if multi_marked == 0 or not tuning_config.outputs.filter_out_multimarked_files:
        results_line = [file_name, str(image_path), str(new_file_path), score] + resp_array
        pd.DataFrame(results_line, dtype=str).T.to_csv(
            outputs_namespace.files_obj["Results"],
            mode="a",
            quoting=QUOTE_NONNUMERIC,
            header=False,
            index=False,
        )
    else:
        mm_path = paths.multi_marked_dir / file_name
        mm_line = [file_name, str(image_path), str(mm_path), "NA"] + resp_array
        pd.DataFrame(mm_line, dtype=str).T.to_csv(
            outputs_namespace.files_obj["MultiMarked"],
            mode="a",
            quoting=QUOTE_NONNUMERIC,
            header=False,
            index=False,
        )

    # Codificar imagen alineada para uso en imagen de revisión
    aligned_png = None
    if in_omr is not None:
        _ok, _buf = cv2.imencode(".png", in_omr)
        if _ok:
            aligned_png = _buf.tobytes()

    return {
        "ok": True,
        "workspace": workspace,
        "answers": omr_response,
        "_debug_positions": debug_positions,
        "_aligned_image": aligned_png,
        "calidad_imagen": calidad.to_dict(),
        "calidad_alineacion": alignment_quality,
        "score": score,
        "multi_marked": multi_marked,
        "error": None,
        "had_evaluation": evaluation_config is not None,
        "output_dir": out_dir,
        "output_columns_order": list(template.output_columns),
    }
