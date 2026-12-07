from __future__ import annotations
import argparse, json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "variable_map.json"
OUT = ROOT / "dashboard" / "data" / "analysis.json"

def read_data(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path, low_memory=False)
    if suffix == ".sav":
        import pyreadstat
        df, _ = pyreadstat.read_sav(path)
        return df
    if suffix == ".sas7bdat":
        import pyreadstat
        df, _ = pyreadstat.read_sas7bdat(path)
        return df
    raise ValueError("지원 형식: .csv, .sav, .sas7bdat")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="KNHANES 원시자료 파일 경로")
    args = parser.parse_args()
    source = Path(args.input)
    if not source.exists():
        raise FileNotFoundError(source)
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    required = ["year", "income_variable", "dental_unmet_variable"]
    missing = [k for k in required if cfg.get(k) in (None, "", [])]
    if missing:
        raise SystemExit(
            "분석 중단: config/variable_map.json에 확인된 변수 매핑이 필요합니다: "
            + ", ".join(missing)
            + ". 해당 연도 KNHANES 이용지침서에서 변수명과 코드값을 확인하세요."
        )
    df = read_data(source)
    income, unmet = cfg["income_variable"], cfg["dental_unmet_variable"]
    for col in [income, unmet]:
        if col not in df.columns:
            raise SystemExit(f"분석 중단: 설정한 변수 '{col}'이 입력 자료에 없습니다.")
    data = df[[income, unmet]].copy().dropna()
    yes = cfg.get("unmet_yes_codes", [])
    if not yes:
        raise SystemExit("분석 중단: 미충족 치과진료 '예' 응답 코드(unmet_yes_codes)를 설정하세요.")
    data["unmet_flag"] = data[unmet].isin(yes)
    labels = cfg.get("income_codes", {})
    rows = []
    for code, label in labels.items():
        group = data[data[income].astype(str) == str(code)]
        if group.empty:
            continue
        rows.append({
            "income_code": str(code),
            "income_level": str(label),
            "sample_n": int(len(group)),
            "unmet_count": int(group["unmet_flag"].sum()),
            "unmet_rate_unweighted": round(float(group["unmet_flag"].mean() * 100), 2)
        })
    result = {
        "status": "unweighted_descriptive",
        "source": "질병관리청 국민건강영양조사(KNHANES)",
        "year": cfg["year"],
        "indicator": "치과 미충족 의료 경험률",
        "unit": "%",
        "weight_applied": False,
        "warning": "현재 값은 단순 비가중 기술통계입니다. 공식 모집단 추정치로 해석하지 마세요. 복합표본설계 분석은 조사 지침에 따라 별도 수행해야 합니다.",
        "n_valid": int(len(data)),
        "groups": rows
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장 완료: {OUT}")

if __name__ == "__main__":
    main()
