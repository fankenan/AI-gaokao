"""知识索引 - 直接文件匹配（不依赖向量检索的快速通道）"""
import re
from pathlib import Path
from typing import Optional

from .config import AppConfig


class KnowledgeIndex:
    """管理知识库文件索引，支持通过实体名称直接查找"""

    def __init__(self, config: AppConfig):
        self.config = config
        self.root = config.knowledge_root_path
        self._school_names: list[str] = []
        self._school_index: dict[str, list[Path]] = {}
        self._major_names: list[str] = []
        self._major_index: dict[str, list[Path]] = {}
        self._province_names: list[str] = []
        self._province_index: dict[str, list[Path]] = {}
        self._initialized = False

    @property
    def school_names(self) -> list[str]:
        if not self._initialized:
            self._build_indexes()
        return self._school_names

    @property
    def major_names(self) -> list[str]:
        if not self._initialized:
            self._build_indexes()
        return self._major_names

    @property
    def province_names(self) -> list[str]:
        if not self._initialized:
            self._build_indexes()
        return self._province_names

    def _build_indexes(self) -> None:
        self._school_index = self._build_file_index(self.root / "03_院校库")
        self._school_names = sorted(self._school_index.keys(), key=lambda x: -len(x))
        self._major_index = self._build_file_index(self.root / "04_专业库")
        self._major_names = sorted(self._major_index.keys(), key=lambda x: -len(x))
        self._province_index = self._build_province_index()
        self._province_names = sorted(self._province_index.keys(), key=lambda x: -len(x))
        self._initialized = True

    def _build_file_index(self, directory: Path) -> dict[str, list[Path]]:
        if not directory.exists():
            return {}
        index: dict[str, list[Path]] = {}
        for fp in directory.rglob("*.md"):
            name = fp.stem
            if re.search(r'README|索引|总说明|总表', name):
                continue
            index.setdefault(name, []).append(fp)
        return index

    def _build_province_index(self) -> dict[str, list[Path]]:
        if not self.root.exists():
            return {}
        index: dict[str, list[Path]] = {}
        province_dir = self.root / "02_省份数据"
        policy_dir = self.root / "01_政策规则"
        if province_dir.exists():
            for entry in province_dir.iterdir():
                if not entry.is_dir():
                    continue
                province = entry.name
                files: list[Path] = []
                policy_file = policy_dir / f"{province}_2026_普通高考政策框架.md"
                data_file = entry / f"{province}_录取数据总览.md"
                if policy_file.exists():
                    files.append(policy_file)
                if data_file.exists():
                    files.append(data_file)
                if files:
                    index[province] = files
        return index

    def extract_entities(self, text: str, candidates: list[str]) -> list[str]:
        normalized = text.replace("(", "（").replace(")", "）")
        return [c for c in candidates if c in normalized]

    def extract_school_names(self, text: str) -> list[str]:
        exact = self.extract_entities(text, self.school_names)
        if exact:
            return exact
        names: set[str] = set()
        for m in re.finditer(r'([一-龥A-Za-z0-9（）·]{2,30}(?:大学|学院))', text):
            raw = m.group(1).strip()
            for part in re.split(r'还是|或者|或|和|与|跟|及|、|，|,', raw):
                part = part.strip()
                if not re.search(r'(大学|学院)$', part):
                    continue
                if "什么大学" in part or "哪个大学" in part or "什么学校" in part:
                    continue
                names.add(part)
        return list(names)

    def extract_major_names(self, text: str) -> list[str]:
        return self.extract_entities(text, self.major_names)

    def extract_province_names(self, text: str) -> list[str]:
        return self.extract_entities(text, self.province_names)

    def read_snippet(self, filepath: Path, max_length: int = 1600) -> str:
        try:
            text = filepath.read_text(encoding="utf-8")
            text = re.sub(r'^---[\s\S]*?---\s*', '', text, flags=re.MULTILINE)
            text = re.sub(r'\[\[([^\]]+)\]\]', r'\1', text)
            text = text.strip()
            return text[:max_length]
        except Exception:
            return ""

    def get_school_files(self, name: str) -> list[Path]:
        return self._school_index.get(name, [])

    def get_major_files(self, name: str) -> list[Path]:
        return self._major_index.get(name, [])

    def get_province_files(self, name: str) -> list[Path]:
        return self._province_index.get(name, [])

    def build_direct_hits(self, prompt: str, route: str) -> list[dict]:
        hits: list[dict] = []
        school_names = self.extract_school_names(prompt)
        major_names = self.extract_major_names(prompt)
        province_names = self.extract_province_names(prompt)

        def _push(collection: str, fp: Path, score: float = 99.0):
            try:
                rel = str(fp.relative_to(self.root)).replace("\\", "/")
            except ValueError:
                rel = str(fp)
            hits.append({
                "collection": collection,
                "score": score,
                "title": rel,
                "path": rel,
                "summary": self.read_snippet(fp),
            })

        if route == "school_consult":
            for name in school_names:
                for fp in self.get_school_files(name):
                    _push("gaokao_schools", fp, 120.0)

        if route in ("major_consult", "score_tendency", "family_emotion"):
            for name in major_names:
                for fp in self.get_major_files(name):
                    _push("gaokao_majors", fp, 118.0)

        if route in ("policy_consult", "score_tendency"):
            for prov in province_names:
                for fp in self.get_province_files(prov):
                    coll = "gaokao_policies_rules" if "01_政策规则" in str(fp) else "gaokao_province_data"
                    _push(coll, fp, 116.0)

        return hits
