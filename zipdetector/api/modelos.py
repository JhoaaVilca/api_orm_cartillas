"""Esquemas Pydantic para request y response de la API."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class RespuestaPregunta(BaseModel):
    numero: int
    detectada: str = Field(description="Letra detectada por el OMR (A-E o vacio)")
    correcta: str | None = Field(default=None, description="Letra correcta (solo en /calificar)")
    puntos: float | None = Field(default=None)
    marca: str | None = Field(default=None, description="C=correcto, X=incorrecto, I=invalida (multi-marca)")


class ResumenCalificacion(BaseModel):
    correctas: int = 0
    incorrectas: int = 0
    invalidas: int = 0
    sin_respuesta: int = 0
    puntaje: float = 0.0
    puntaje_posible: float = 0.0
    porcentaje: float = 0.0


class DeteccionResponse(BaseModel):
    ok: bool
    error: str | None = None
    modelo: str = ""
    num_preguntas: int = 0
    respuestas: list[RespuestaPregunta] = []
    dni: str | None = Field(
        default=None,
        description="DNI detectado desde el grid de digitos (solo plantillas academia). Vacio si no se detecto.",
    )
    imagen_verificada: str | None = Field(
        default=None,
        description="Imagen con marcas de verificacion, codificada en base64 (PNG)",
    )
    debug_positions: dict[str, dict[str, Any]] | None = Field(
        default=None,
        description="Coordenadas y burbujas seleccionadas por pregunta para depuracion",
    )


class CalificacionResponse(BaseModel):
    ok: bool
    error: str | None = None
    modelo: str = ""
    num_preguntas: int = 0
    respuestas: list[RespuestaPregunta] = []
    dni: str | None = Field(
        default=None,
        description="DNI detectado desde el grid de digitos (solo plantillas academia). Vacio si no se detecto.",
    )
    resumen: ResumenCalificacion = ResumenCalificacion()
    imagen_verificada: str | None = Field(
        default=None,
        description="Imagen con marcas de verificacion, codificada en base64 (PNG)",
    )
    debug_positions: dict[str, dict[str, Any]] | None = Field(
        default=None,
        description="Coordenadas y burbujas seleccionadas por pregunta para depuracion",
    )


class PlantillaInfo(BaseModel):
    nombre: str
    num_preguntas: int
    tiene_config: bool


class PlantillasResponse(BaseModel):
    plantillas: list[PlantillaInfo] = []


class RevisionResponse(BaseModel):
    ok: bool
    error: str | None = None
    modelo: str = ""
    num_preguntas: int = 0
    respuestas: list[RespuestaPregunta] = []
    dni: str | None = Field(
        default=None,
        description="DNI detectado desde el grid de digitos (solo plantillas academia). Vacio si no se detecto.",
    )
    resumen: ResumenCalificacion = ResumenCalificacion()
    imagen_revision_url: str | None = Field(
        default=None,
        description="URL relativa de la imagen de revision con circulos verde/rojo",
    )
    ruta_debug: str | None = Field(
        default=None,
        description="Ruta del archivo guardado en uploads/debug/",
    )
    debug_positions: dict[str, dict[str, Any]] | None = Field(
        default=None,
        description="Coordenadas y burbujas seleccionadas por pregunta para depuracion",
    )


class SaludResponse(BaseModel):
    status: str = "ok"
    motor: str = "cargado"
    plantillas_disponibles: int = 0
