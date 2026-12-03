"""On-video labels in English, Korean and Vietnamese (code, logs and CSV stay English)."""

from heatguard_core import WorkloadLevel
from heatguard_viz.options import Language

_S: dict[str, dict[str, str]] = {
    "unknown": {"en": "Unidentified", "ko": "미확인", "vi": "Chưa xác định"},
    "measuring": {"en": "Measuring", "ko": "측정 중", "vi": "Đang đo"},
    "light": {"en": "Light", "ko": "저강도", "vi": "Nhẹ"},
    "moderate": {"en": "Moderate", "ko": "중강도", "vi": "Trung bình"},
    "heavy": {"en": "Heavy", "ko": "고강도", "vi": "Nặng"},
    "too_slow": {"en": "Too slow", "ko": "처리 지연", "vi": "Xử lý chậm"},
    "stale": {"en": "No video", "ko": "영상 없음", "vi": "Không có video"},
    "na": {"en": "N/A", "ko": "N/A", "vi": "N/A"},
    "dummy": {"en": "DUMMY", "ko": "더미", "vi": "GIẢ LẬP"},
    "risk": {"en": "Risk", "ko": "위험", "vi": "Nguy cơ"},
    "fall": {"en": "FALL", "ko": "낙상", "vi": "NGÃ"},
    "skin": {"en": "Skin", "ko": "피부", "vi": "Da"},
    "worker": {"en": "Worker", "ko": "작업자", "vi": "Công nhân"},
    "where": {"en": "Where", "ko": "위치", "vi": "Vị trí"},
    "level": {"en": "Intensity", "ko": "강도", "vi": "Cường độ"},
    "work_time": {"en": "Work time", "ko": "작업시간", "vi": "Thời gian"},
    "scores": {"en": "W  T  S  B", "ko": "W  T  S  B", "vi": "W  T  S  B"},
    "absent": {"en": "Away {t}", "ko": "부재 {t}", "vi": "Vắng {t}"},
    "no_workers": {
        "en": "No workers identified yet",
        "ko": "식별된 작업자 없음",
        "vi": "Chưa nhận diện công nhân",
    },
    "title": {"en": "HeatGuard", "ko": "HeatGuard", "vi": "HeatGuard"},
    "help": {
        "en": "keys: 1-0 overlays  u HUD  p panel  l language  h help  q quit",
        "ko": "키: 1-0 표시 항목  u HUD  p 패널  l 언어  h 도움말  q 종료",
        "vi": "phím: 1-0 lớp hiển thị  u HUD  p bảng  l ngôn ngữ  h trợ giúp  q thoát",
    },
}


def tr(lang: Language, key: str, **kwargs: object) -> str:
    entry = _S.get(key, {})
    text = entry.get(lang) or entry.get("en") or key
    return text.format(**kwargs) if kwargs else text


def level_name(lang: Language, level: WorkloadLevel | None) -> str:
    return tr(lang, "measuring" if level is None else level.value)
