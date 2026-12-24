"""Second path: adds copy by copy and walks the calendar day by day."""
import datetime


def answer(facts):
    total = 0
    for _ in range(facts["copies"]):
        total += facts["each_gb"]
    day = datetime.date.fromisoformat(facts["start"])
    for _ in range(facts["days"]):
        day = day + datetime.timedelta(days=1)
    return {"total": f"{total} GB", "end": str(day), "copies": facts["copies"], "fits": not total > facts["disk_gb"]}
