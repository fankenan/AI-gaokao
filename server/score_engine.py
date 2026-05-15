"""录取数据查询引擎 - SQLite 历史录取数据"""
import re
import sqlite3
from pathlib import Path
from typing import Optional

from .config import AppConfig


class ScoreEngine:
    def __init__(self, config: AppConfig):
        self.config = config
        if config.score_db_path:
            self.db_path = Path(config.score_db_path)
        else:
            self.db_path = config.knowledge_root_path / "07_录取数据" / "gaokao_2025.db"

    def _connect(self) -> Optional[sqlite3.Connection]:
        if not self.db_path.exists():
            return None
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _subject_clause(self, hints: list[str], column: str = "subject") -> tuple[str, list]:
        if not hints:
            return "", []
        placeholders = ",".join(["?"] * len(hints))
        return f" AND {column} IN ({placeholders})", hints

    def query_province_lines(self, province: str, subject_hints: list[str] = None) -> list[dict]:
        if subject_hints is None:
            subject_hints = []
        conn = self._connect()
        if not conn:
            return []
        try:
            clause, params = self._subject_clause(subject_hints)
            sql = f"""SELECT province, year, batch, subject, score_line, source
                      FROM province_lines WHERE province = ?{clause}
                      ORDER BY year DESC,
                        CASE WHEN batch LIKE '%本科%' THEN 0
                             WHEN batch LIKE '%特殊类型%' THEN 1 ELSE 9 END"""
            rows = conn.execute(sql, [province] + params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def query_school_scores(self, province: str, school: str,
                            subject_hints: list[str] = None) -> list[dict]:
        if subject_hints is None:
            subject_hints = []
        conn = self._connect()
        if not conn:
            return []
        try:
            clause, params = self._subject_clause(subject_hints)
            sql = f"""SELECT school, province, year, batch, subject, min_score, min_rank,
                             plan_count, score_line, source, note
                      FROM school_scores
                      WHERE province = ? AND school = ? AND batch NOT LIKE '%专科%'{clause}
                      ORDER BY year DESC,
                        CASE WHEN batch LIKE '%本科%' OR batch LIKE '%常规批%' THEN 0 ELSE 9 END,
                        min_rank ASC, min_score DESC
                      LIMIT 8"""
            rows = conn.execute(sql, [province, school] + params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def query_major_scores(self, province: str, major: str, school: str = "",
                           subject_hints: list[str] = None) -> list[dict]:
        if subject_hints is None:
            subject_hints = []
        conn = self._connect()
        if not conn:
            return []
        try:
            clause, params = self._subject_clause(subject_hints)
            major_like = f"%{major}%"
            sql = f"""SELECT school, province, year, batch, subject, major_group, major,
                             min_score, min_rank, plan_count, source, note
                      FROM major_scores
                      WHERE province = ? AND major LIKE ? ESCAPE '\\'
                        AND batch NOT LIKE '%专科%'{clause}"""
            sql_params = [province, major_like] + params
            if school:
                sql += " AND school = ?"
                sql_params.append(school)
            sql += """ ORDER BY year DESC,
                        CASE WHEN batch LIKE '%本科%' OR batch LIKE '%常规批%' THEN 0 ELSE 9 END,
                        min_rank ASC, min_score DESC
                      LIMIT 12"""
            rows = conn.execute(sql, sql_params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def pick_representative(self, rows: list[dict]) -> Optional[dict]:
        if not rows:
            return None
        return sorted(rows, key=lambda r: (
            -(r.get("year") or 0),
            1 if "本科" not in (r.get("batch") or "") else 0,
            r.get("min_rank") if r.get("min_rank") else 9999999,
            -(r.get("min_score") or 0),
        ))[0]

    def pick_province_line(self, lines: list[dict], representative: dict = None) -> Optional[dict]:
        if not lines:
            return None
        if representative:
            for row in lines:
                if row.get("batch") == representative.get("batch"):
                    if not representative.get("subject") or not row.get("subject") or row["subject"] == representative["subject"]:
                        return row
        return sorted(lines, key=lambda r: (
            0 if re.search(r'本科批$|本科一批|普通类一段', r.get("batch") or "") else
            1 if "本科" in (r.get("batch") or "") else
            2 if "特殊类型" in (r.get("batch") or "") else 9
        ))[0] if lines else None

    def infer_score_band(self, user_score: int, target_score: int) -> Optional[dict]:
        gap = user_score - target_score
        if gap >= 20:
            return {"label": "偏稳", "gap": gap}
        if gap >= 10:
            return {"label": "可稳", "gap": gap}
        if gap >= 3:
            return {"label": "可搏", "gap": gap}
        if gap >= -8:
            return {"label": "冲", "gap": gap}
        return {"label": "高风险", "gap": gap}

    def infer_rank_band(self, user_rank: int, target_rank: int) -> Optional[dict]:
        gap = target_rank - user_rank
        if gap >= 5000:
            return {"label": "偏稳", "gap": gap}
        if gap >= 1500:
            return {"label": "可稳", "gap": gap}
        if gap >= 0:
            return {"label": "可搏", "gap": gap}
        if gap >= -3000:
            return {"label": "冲", "gap": gap}
        return {"label": "高风险", "gap": gap}

    def parse_first_score(self, text: str) -> Optional[int]:
        matches = re.findall(r'(?<!\d)(\d{3})(?!\d)|(?<!\d)(\d{4})(?!\d)', str(text))
        for m in matches:
            n = int(m)
            if 100 <= n <= 900:
                return n
        return None

    def parse_rank(self, text: str) -> Optional[int]:
        m = re.search(r'(?:位次|排名|名次)\s*(?:是|大概|约|在)?\s*(\d{1,7})', str(text))
        return int(m.group(1)) if m else None

    def get_subject_hints(self, prompt: str, major: str = "") -> list[str]:
        text = str(prompt)
        if re.search(r'物化|物理|理科|理工|工科|物化生|物生地|物地生', text):
            return ["物理类", "理科", "综合改革", "综合"]
        if re.search(r'历史|文科|史地政|政史地|文史', text):
            return ["历史类", "文科", "综合改革", "综合"]
        mt = str(major)
        if re.search(r'工程|计算机|软件|电子|通信|电气|自动化|人工智能|数据|网络安全|医学|临床|口腔|护理|药学|数学|物理|化学|生物|机械|材料|土木|建筑|集成电路|信息', mt):
            return ["物理类", "理科", "综合改革", "综合"]
        if re.search(r'新闻|传播|法学|会计|金融|经济|教育|汉语言|外语|历史|哲学|社会学|政治|广告|新媒体', mt):
            return ["历史类", "文科", "综合改革", "综合"]
        return []

    def analyze(self, prompt: str, province: str, school: str, major: str,
                route: str) -> dict:
        """综合分数分析主入口"""
        if route != "score_tendency" and not re.search(r'多少分|位次|录取|能不能上|能不能报|稳不稳|冲稳保', str(prompt)):
            return {"context": "", "hits": [], "meta": None}

        conn = self._connect()
        if not conn:
            return {
                "context": "07_录取数据 当前不可用，本轮先按知识库文档和通用经验做分析。",
                "hits": [],
                "meta": {"dbUnavailable": True},
            }
        conn.close()

        score = self.parse_first_score(prompt)
        rank = self.parse_rank(prompt)
        subject_hints = self.get_subject_hints(prompt, major)
        lines = self.query_province_lines(province, subject_hints)
        school_rows = self.query_school_scores(province, school, subject_hints) if school else []
        major_rows = self.query_major_scores(province, major, school, subject_hints) if major else []

        representative = self.pick_representative(major_rows or school_rows)
        line_row = self.pick_province_line(lines, representative)

        if not province and not school and not major:
            return {"context": "", "hits": [], "meta": None}

        score_band = self.infer_score_band(score, representative["min_score"]) \
            if (representative and score is not None and representative.get("min_score")) else None
        rank_band = self.infer_rank_band(rank, representative["min_rank"]) \
            if (representative and rank is not None and representative.get("min_rank")) else None
        tendency = (rank_band or score_band or {}).get("label", "")

        lines_text = [f"07数据库命中情况：{province or '未识别省份'}{'，学校 ' + school if school else ''}{'，专业 ' + major if major else ''}。"]

        if line_row:
            lines_text.append(
                f"省控线参考：{line_row['year']} 年 {line_row['province']}{line_row['batch']}"
                f"{'（' + line_row['subject'] + '）' if line_row.get('subject') else ''} "
                f"控制线约 {line_row['score_line']} 分。")

        if representative:
            parts = [f"{representative['year']} 年{representative['province']}{representative['school']}"]
            if representative.get("major"):
                parts.append(f" {representative['major']}")
            if representative.get("batch"):
                parts.append(f" {representative['batch']}")
            if representative.get("subject"):
                parts.append(f" {representative['subject']}")
            parts.append(f"，最低分约 {representative.get('min_score', '待补')}")
            parts.append(f"，最低位次约 {representative.get('min_rank', '待补')}")
            lines_text.append(f"历史录取参考：{''.join(parts)}。")

        if rank is not None and representative and representative.get("min_rank"):
            band_label = rank_band['label'] if rank_band else '待判断'
            lines_text.append(f"当前用户给了位次，优先按位次判断；按历史最低位次对比，目前更像 [{band_label}] 区间。")
        elif score is not None and representative and representative.get("min_score"):
            band_label = score_band['label'] if score_band else '待判断'
            lines_text.append(f"当前用户只给了分数没给位次，按历史分数粗判断；更像 [{band_label}] 区间。")
        elif score is not None and line_row and line_row.get("score_line"):
            line_gap = score - line_row["score_line"]
            lines_text.append(f"如果只看本科控制线，你目前比这条线高约 {line_gap} 分，只能说明有本科机会，不等于具体学校一定稳。")

        if score is not None and rank is None:
            lines_text.append("如果你能补充本省位次，这类判断会比只看分数更稳得多。")

        lines_text.append("注意：以上都是基于已入库历史数据做的简单倾向判断，只能看趋势，不能等同于你今年最终录取结果。")

        hits = []
        if line_row:
            hits.append({
                "collection": "gaokao_score_rules",
                "score": 130,
                "title": f"07_录取数据/{line_row['province']}_控制线_{line_row['year']}",
                "path": "07_录取数据/gaokao_2025.db#province_lines",
                "summary": f"{line_row['province']} {line_row['year']} {line_row['batch']} {line_row.get('subject', '')} 控制线 {line_row['score_line']}，来源：{line_row.get('source', '待补')}",
            })
        if representative:
            maj = f"_{representative['major']}" if representative.get("major") else ""
            table = "major_scores" if representative.get("major") else "school_scores"
            hits.append({
                "collection": "gaokao_score_rules",
                "score": 129,
                "title": f"07_录取数据/{representative['school']}{maj}_{representative['province']}_{representative['year']}",
                "path": f"07_录取数据/gaokao_2025.db#{table}",
                "summary": f"{representative['province']} {representative['year']} {representative['school']}"
                           f"{' ' + representative['major'] if representative.get('major') else ''}"
                           f"{' ' + representative['batch'] if representative.get('batch') else ''}"
                           f"{' ' + representative['subject'] if representative.get('subject') else ''}"
                           f"，最低分 {representative.get('min_score', '待补')}"
                           f"，最低位次 {representative.get('min_rank', '待补')}"
                           f"，来源：{representative.get('source', '待补')}",
            })

        return {
            "context": "\n".join(lines_text),
            "hits": hits,
            "meta": {
                "province": province, "school": school, "major": major,
                "score": score, "rank": rank, "preferRank": True,
                "scoreOnlyRoughEstimate": score is not None and rank is None,
                "tendency": tendency,
                "lineRow": line_row, "representative": representative,
            },
        }
