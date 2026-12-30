"""Validation for editable digital-human asset manifests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class DigitalHumanManifestError(ValueError):
    """Raised when a digital-human manifest is incomplete or unsafe."""


REQUIRED_ANIMATIONS = {"idle", "speaking"}
EXPECTED_AXES = {"up": "Y", "forward": "-Z", "units": "meters"}


@dataclass(frozen=True)
class DigitalHumanProfile:
    identifier: str
    name: str
    model_path: str
    skeleton_path: str
    animations: tuple[str, ...]
    voices: tuple[str, ...]
    license: str
    consent_status: str
    axes: dict[str, str]
    playback_verified: bool = False

    @property
    def is_playable(self) -> bool:
        return (
            self.playback_verified
            and bool(self.model_path)
            and REQUIRED_ANIMATIONS.issubset(set(self.animations))
            and self.consent_status in {"verified", "not-required"}
        )

    def public_status(self) -> dict[str, Any]:
        return {
            "identifier": self.identifier,
            "name": self.name,
            "modelPath": self.model_path,
            "skeletonPath": self.skeleton_path,
            "animations": list(self.animations),
            "voices": list(self.voices),
            "license": self.license,
            "consentStatus": self.consent_status,
            "axes": self.axes,
            "playable": self.is_playable,
            "playbackVerified": self.playback_verified,
        }


def load_digital_human_manifest(path: str | Path) -> DigitalHumanProfile:
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DigitalHumanManifestError("数字人清单无法读取或格式无效。") from error
    if not isinstance(payload, dict) or payload.get("schemaVersion") != 1:
        raise DigitalHumanManifestError("数字人清单版本无效。")
    animations = payload.get("animations")
    voices = payload.get("voices")
    axes = payload.get("axes")
    if not isinstance(animations, list) or not all(
        isinstance(item, str) and item for item in animations
    ):
        raise DigitalHumanManifestError("数字人动画列表无效。")
    if not isinstance(voices, list) or not all(
        isinstance(item, str) and item for item in voices
    ):
        raise DigitalHumanManifestError("数字人音色列表无效。")
    if not isinstance(axes, dict) or axes != EXPECTED_AXES:
        raise DigitalHumanManifestError("数字人坐标轴或单位不符合约定。")
    consent = str(payload.get("consentStatus", ""))
    if consent not in {"verified", "not-required", "pending", "rejected"}:
        raise DigitalHumanManifestError("数字人授权状态无效。")
    identifier = str(payload.get("id", "")).strip()
    name = str(payload.get("name", "")).strip()
    license_name = str(payload.get("license", "")).strip()
    if not identifier or not name or not license_name:
        raise DigitalHumanManifestError("数字人编号、名称和许可信息不能为空。")
    return DigitalHumanProfile(
        identifier=identifier[:80],
        name=name[:120],
        model_path=str(payload.get("modelPath", ""))[:500],
        skeleton_path=str(payload.get("skeletonPath", ""))[:500],
        animations=tuple(animations[:40]),
        voices=tuple(voices[:80]),
        license=license_name[:255],
        consent_status=consent,
        axes=dict(axes),
        playback_verified=payload.get("playbackVerified") is True,
    )
