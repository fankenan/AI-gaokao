#!/usr/bin/env python3
"""初始化 SQLite 录取数据库，注入种子数据"""
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "gaokao_2025.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def main():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    c = conn.cursor()

    # 建表
    c.executescript("""
        CREATE TABLE IF NOT EXISTS school_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school TEXT NOT NULL, province TEXT NOT NULL,
            year INTEGER NOT NULL DEFAULT 2025,
            batch TEXT NOT NULL, subject TEXT NOT NULL,
            min_score INTEGER, avg_score INTEGER, max_score INTEGER,
            min_rank INTEGER, plan_count INTEGER, actual_count INTEGER,
            score_line INTEGER, source TEXT DEFAULT '待补', note TEXT,
            UNIQUE(school, province, year, batch, subject)
        );
        CREATE TABLE IF NOT EXISTS major_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school TEXT NOT NULL, province TEXT NOT NULL,
            year INTEGER NOT NULL DEFAULT 2025,
            batch TEXT NOT NULL, subject TEXT NOT NULL,
            major_group TEXT, major TEXT NOT NULL,
            min_score INTEGER, avg_score INTEGER, max_score INTEGER,
            min_rank INTEGER, plan_count INTEGER, actual_count INTEGER,
            source TEXT DEFAULT '待补', note TEXT,
            UNIQUE(school, province, year, batch, subject, major)
        );
        CREATE TABLE IF NOT EXISTS province_lines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            province TEXT NOT NULL, year INTEGER NOT NULL DEFAULT 2025,
            batch TEXT NOT NULL, subject TEXT NOT NULL,
            score_line INTEGER NOT NULL, source TEXT DEFAULT '待补',
            UNIQUE(province, year, batch, subject)
        );
        CREATE INDEX IF NOT EXISTS idx_ss_school ON school_scores(school);
        CREATE INDEX IF NOT EXISTS idx_ss_prov ON school_scores(province);
        CREATE INDEX IF NOT EXISTS idx_ss_sp ON school_scores(school, province);
        CREATE INDEX IF NOT EXISTS idx_ms_school ON major_scores(school);
        CREATE INDEX IF NOT EXISTS idx_ms_major ON major_scores(major);
        CREATE INDEX IF NOT EXISTS idx_ms_sp ON major_scores(school, province);
    """)

    # 注入控制线数据
    lines = [
        ("北京", "本科批", "综合改革", 434, "北京教育考试院"),
        ("北京", "特殊类型线", "综合改革", 523, "北京教育考试院"),
        ("天津", "本科批", "综合改革", 472, "天津招考资讯网"),
        ("天津", "特殊类型线", "综合改革", 563, "天津招考资讯网"),
        ("上海", "本科批", "综合改革", 403, "上海教育考试院"),
        ("上海", "特殊类型线", "综合改革", 503, "上海教育考试院"),
        ("浙江", "一段线", "综合改革", 488, "浙江教育考试院"),
        ("山东", "一段线", "综合改革", 443, "山东教育招生考试院"),
        ("河北", "本科批", "物理类", 439, "河北教育考试院"),
        ("河北", "本科批", "历史类", 430, "河北教育考试院"),
        ("辽宁", "本科批", "物理类", 362, "辽宁招生考试之窗"),
        ("辽宁", "本科批", "历史类", 404, "辽宁招生考试之窗"),
        ("江苏", "本科批", "物理类", 448, "江苏教育考试院"),
        ("江苏", "本科批", "历史类", 474, "江苏教育考试院"),
        ("福建", "本科批", "物理类", 431, "福建教育考试院"),
        ("福建", "本科批", "历史类", 453, "福建教育考试院"),
        ("湖北", "本科批", "物理类", 424, "湖北招生信息网"),
        ("湖北", "本科批", "历史类", 432, "湖北招生信息网"),
        ("湖南", "本科批", "物理类", 422, "湖南教育考试院"),
        ("湖南", "本科批", "历史类", 438, "湖南教育考试院"),
        ("广东", "本科批", "物理类", 439, "广东教育考试院"),
        ("广东", "本科批", "历史类", 433, "广东教育考试院"),
        ("重庆", "本科批", "物理类", 427, "重庆教育考试院"),
        ("重庆", "本科批", "历史类", 458, "重庆教育考试院"),
        ("安徽", "本科批", "物理类", 425, "安徽教育招生考试院"),
        ("安徽", "本科批", "历史类", 440, "安徽教育招生考试院"),
        ("河南", "本科一批", "理科", 514, "河南招生考试信息网"),
        ("河南", "本科一批", "文科", 547, "河南招生考试信息网"),
        ("河南", "本科二批", "理科", 409, "河南招生考试信息网"),
        ("河南", "本科二批", "文科", 465, "河南招生考试信息网"),
        ("四川", "本科一批", "理科", 539, "四川教育考试院"),
        ("四川", "本科一批", "文科", 527, "四川教育考试院"),
        ("四川", "本科二批", "理科", 459, "四川教育考试院"),
        ("四川", "本科二批", "文科", 457, "四川教育考试院"),
    ]

    for row in lines:
        c.execute(
            "INSERT OR REPLACE INTO province_lines (province, year, batch, subject, score_line, source) VALUES (?, 2025, ?, ?, ?, ?)",
            row
        )

    # 注入代表性院校数据
    schools = [
        ("清华大学", "山东", "常规批", "综合改革", 689, 68, 72, "山东教育招生考试院"),
        ("北京大学", "山东", "常规批", "综合改革", 687, 85, 40, "山东教育招生考试院"),
        ("复旦大学", "山东", "常规批", "综合改革", 678, 280, 36, "山东教育招生考试院"),
        ("上海交通大学", "山东", "常规批", "综合改革", 680, 230, 55, "山东教育招生考试院"),
        ("浙江大学", "山东", "常规批", "综合改革", 676, 340, 80, "山东教育招生考试院"),
        ("南京大学", "山东", "常规批", "综合改革", 672, 470, 52, "山东教育招生考试院"),
        ("中山大学", "广东", "本科批", "物理类", 620, 9500, 2800, "广东教育考试院"),
        ("华南理工大学", "广东", "本科批", "物理类", 615, 11500, 2200, "广东教育考试院"),
        ("郑州大学", "河南", "本科一批", "理科", 572, 42000, 5600, "河南招生考试信息网"),
        ("北京航空航天大学", "北京", "本科批", "综合改革", 660, 1300, 250, "北京教育考试院"),
    ]

    for row in schools:
        c.execute(
            "INSERT OR REPLACE INTO school_scores (school, province, year, batch, subject, min_score, min_rank, plan_count, source) VALUES (?, ?, 2025, ?, ?, ?, ?, ?, ?)",
            row
        )

    conn.commit()
    c.execute("SELECT COUNT(*) FROM province_lines")
    line_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM school_scores")
    school_count = c.fetchone()[0]

    print(f"[OK] 数据库初始化完成: {DB_PATH}")
    print(f"  控制线: {line_count} 条")
    print(f"  院校录取: {school_count} 条")
    print(f"  提醒: 当前为种子数据，后续可导入完整数据")

    conn.close()


if __name__ == "__main__":
    main()
