import json
import os
from datetime import datetime
from typing import Optional

from app.models.profile_model import MergeProfile, ProfileRule, ProfileTransform
from app.utils.paths import get_profiles_dir
from app.utils.strings import slugify


class ProfileManager:
    """
    Manages reusable merge profiles.
    Profiles store column mappings and transformations for reuse.
    """

    def __init__(self, profiles_dir: Optional[str] = None):
        self.profiles_dir = profiles_dir or str(get_profiles_dir())
        os.makedirs(self.profiles_dir, exist_ok=True)

    def save_profile(self, profile: MergeProfile) -> str:
        now = datetime.now()
        if profile.created_at is None:
            profile.created_at = now
        profile.updated_at = now

        filename = self._sanitize_filename(profile.name) + ".json"
        filepath = os.path.join(self.profiles_dir, filename)

        data = profile.model_dump(mode="json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

        return filepath

    def load_profile(self, name_or_path: str) -> MergeProfile:
        filepath = self._resolve_path(name_or_path)

        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Profile not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        data.setdefault("rules", [])
        data.setdefault("transformations", [])

        if data.get("rules"):
            data["rules"] = [ProfileRule(**r) if isinstance(r, dict) else r for r in data["rules"]]
        if data.get("transformations"):
            data["transformations"] = [
                ProfileTransform(**t) if isinstance(t, dict) else t for t in data["transformations"]
            ]

        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])

        return MergeProfile(**data)

    def list_profiles(self) -> list[dict]:
        results = []
        if not os.path.isdir(self.profiles_dir):
            return results

        for fname in sorted(os.listdir(self.profiles_dir)):
            if not fname.endswith(".json"):
                continue
            filepath = os.path.join(self.profiles_dir, fname)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError):
                continue

            results.append({
                "name": data.get("name", fname.replace(".json", "")),
                "description": data.get("description", ""),
                "filepath": filepath,
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", ""),
            })

        return results

    def delete_profile(self, name: str) -> bool:
        filepath = self._resolve_path(name)
        if os.path.isfile(filepath):
            os.remove(filepath)
            return True
        return False

    def export_profile(self, name: str, output_path: str) -> str:
        filepath = self._resolve_path(name)
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Profile not found: {filepath}")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(filepath, "r", encoding="utf-8") as src:
            content = src.read()
        with open(output_path, "w", encoding="utf-8") as dst:
            dst.write(content)

        return output_path

    def import_profile(self, filepath: str) -> MergeProfile:
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Import file not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        data.setdefault("rules", [])
        data.setdefault("transformations", [])

        if data.get("rules"):
            data["rules"] = [ProfileRule(**r) if isinstance(r, dict) else r for r in data["rules"]]
        if data.get("transformations"):
            data["transformations"] = [
                ProfileTransform(**t) if isinstance(t, dict) else t for t in data["transformations"]
            ]

        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])

        profile = MergeProfile(**data)
        self.save_profile(profile)
        return profile

    def apply_profile(self, profile: MergeProfile, column_mappings: list) -> list:
        rule_map: dict[str, ProfileRule] = {}
        for rule in profile.rules:
            r = rule if isinstance(rule, ProfileRule) else ProfileRule(**rule)
            rule_map[r.source_column] = r

        for mapping in column_mappings:
            src = getattr(mapping, "source_column", None)
            if src is None:
                continue
            rule = rule_map.get(src)
            if rule is None:
                continue

            new_target = rule.target_column
            if new_target and hasattr(mapping, "target_column"):
                setattr(mapping, "target_column", new_target)

            if rule.action and hasattr(mapping, "action"):
                setattr(mapping, "action", rule.action)

            if rule.transformation and hasattr(mapping, "transformation"):
                setattr(mapping, "transformation", rule.transformation)
            if rule.transformation_params and hasattr(mapping, "transformation_params"):
                setattr(mapping, "transformation_params", rule.transformation_params)

        return column_mappings

    def profile_from_mappings(self, name: str, description: str,
                              column_mappings: list) -> MergeProfile:
        rules = []
        seen = set()
        for m in column_mappings:
            src = getattr(m, "source_column", "")
            tgt = getattr(m, "target_column", "")
            if not src or src in seen:
                continue
            seen.add(src)

            action = getattr(m, "action", "keep")
            if action == "drop":
                continue

            rule = ProfileRule(
                source_column=src,
                target_column=tgt or src,
                action=action,
                transformation=getattr(m, "transformation", None),
                transformation_params=getattr(m, "transformation_params", None),
            )
            rules.append(rule)

        return MergeProfile(
            name=name,
            description=description,
            rules=rules,
            transformations=[],
        )

    def get_recent_profiles(self, limit: int = 5) -> list[dict]:
        profiles = self.list_profiles()
        profiles.sort(key=lambda p: p.get("updated_at", ""), reverse=True)
        return profiles[:limit]

    def validate_profile(self, profile: MergeProfile) -> tuple:
        issues = []

        if not profile.name or not profile.name.strip():
            issues.append("Profile name is required.")

        existing = self.list_profiles()
        existing_names = {p["name"] for p in existing}
        if profile.name in existing_names:
            filepath = self._resolve_path(profile.name)
            try:
                existing_profile = self.load_profile(profile.name)
                if existing_profile.created_at != profile.created_at:
                    issues.append(f"A profile with name '{profile.name}' already exists. It will be overwritten.")
            except Exception:
                pass

        if not profile.rules:
            issues.append("Profile has no rules. Add at least one source-to-target mapping.")

        rule_source_cols = set()
        rule_target_cols = set()
        for rule in profile.rules:
            r = rule if isinstance(rule, ProfileRule) else ProfileRule(**rule)
            if not r.source_column:
                issues.append("A rule is missing source_column.")
                continue
            if r.source_column in rule_source_cols:
                issues.append(f"Duplicate source_column '{r.source_column}' in rules.")
            rule_source_cols.add(r.source_column)
            rule_target_cols.add(r.target_column)

        return (len(issues) == 0, issues)

    def _sanitize_filename(self, name: str) -> str:
        slug = slugify(name)
        return slug if slug else "profile"

    def _resolve_path(self, name_or_path: str) -> str:
        if os.path.isabs(name_or_path) and os.path.isfile(name_or_path):
            return name_or_path
        if name_or_path.endswith(".json"):
            return os.path.join(self.profiles_dir, name_or_path)
        filename = self._sanitize_filename(name_or_path) + ".json"
        return os.path.join(self.profiles_dir, filename)
