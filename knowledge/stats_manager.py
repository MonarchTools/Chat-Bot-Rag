"""
Stats Manager - Track usage statistics and feedback.
"""
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta

logger = logging.getLogger("gapgpt.stats")


class StatsManager:
    def __init__(self, data_dir: Path):
        self.stats_file = data_dir / "stats.json"
        self.stats = self._load()

    def _load(self):
        if self.stats_file.exists():
            try:
                return json.loads(self.stats_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"queries": []}

    def _save(self):
        self.stats_file.write_text(
            json.dumps(self.stats, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    def record_query(self, question: str, answer: str, sources: list, found_context: bool):
        """ثبت یک پرسش جدید."""
        self.stats["queries"].append({
            "question": question,
            "answer_length": len(answer),
            "sources_count": len(sources),
            "found_context": found_context,
            "timestamp": datetime.now().isoformat(),
            "feedback": None,
        })
        self._save()
        logger.info(f"Query recorded: {question[:50]}...")

    def record_feedback(self, index: int, feedback: str):
        """ثبت بازخورد کاربر (like/dislike)."""
        if 0 <= index < len(self.stats["queries"]):
            self.stats["queries"][index]["feedback"] = feedback
            self._save()

    def get_summary(self):
        """خلاصه آمار برای نمایش."""
        queries = self.stats["queries"]
        total = len(queries)
        if total == 0:
            return {
                "total_queries": 0,
                "found_context": 0,
                "no_context": 0,
                "likes": 0,
                "dislikes": 0,
                "no_feedback": 0,
                "top_questions": [],
                "daily": {},
            }

        # آمار کلی
        found = sum(1 for q in queries if q["found_context"])
        likes = sum(1 for q in queries if q["feedback"] == "like")
        dislikes = sum(1 for q in queries if q["feedback"] == "dislike")

        # محبوب‌ترین سؤالات
        q_counts = {}
        for q in queries:
            text = q["question"].strip()
            q_counts[text] = q_counts.get(text, 0) + 1
        top = sorted(q_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        # نمودار روزانه (۷ روز اخیر)
        daily = {}
        today = datetime.now().date()
        for i in range(7):
            day = today - timedelta(days=i)
            daily[day.isoformat()] = 0

        for q in queries:
            try:
                day = datetime.fromisoformat(q["timestamp"]).date().isoformat()
                if day in daily:
                    daily[day] += 1
            except Exception:
                pass

        return {
            "total_queries": total,
            "found_context": found,
            "no_context": total - found,
            "likes": likes,
            "dislikes": dislikes,
            "no_feedback": total - likes - dislikes,
            "top_questions": [{"q": q, "count": c} for q, c in top],
            "daily": dict(reversed(list(daily.items()))),
        }

    def clear(self):
        """پاک کردن تمام آمار."""
        self.stats = {"queries": []}
        self._save()
        logger.info("Stats cleared.")