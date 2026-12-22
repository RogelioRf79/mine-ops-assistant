"""Calculation tools for the Mine Ops Assistant. Stdlib only (csv), so no install needed.

The model picks a tool and its arguments; Python does every count and sum.
"""
import csv
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"


def _rows(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def equipment_faults(equipment_id=None, fault_code=None, category=None,
                     date_from=None, date_to=None, group_by=None,
                     equipment_type=None, unplanned_only=False):
    """Count fault entries and sum downtime in equipment_status_log.csv.

    Filters are exact matches (dates are YYYY-MM-DD, inclusive). A planned service or
    repair row has its own fault_code (PM-900), so filtering by fault_code="GPS-201"
    excludes the antenna-cable repair, which is logged as PM-900.
    equipment_type: "Haul truck" or "Shovel". unplanned_only drops PM-900 planned rows.
    group_by: optional column name (e.g. "equipment_id") to get a ranking.
    """
    rows = [
        r for r in _rows("equipment_status_log.csv")
        if (not equipment_id or r["equipment_id"] == equipment_id)
        and (not fault_code or r["fault_code"] == fault_code)
        and (not category or r["category"] == category)
        and (not equipment_type or r["equipment_type"] == equipment_type)
        and not (unplanned_only and r["fault_code"] == "PM-900")
        and (not date_from or r["date"] >= date_from)
        and (not date_to or r["date"] <= date_to)
    ]
    out = {
        "file": "equipment_status_log.csv",
        "count": len(rows),
        "total_downtime_min": sum(int(r["downtime_min"]) for r in rows),
        "entries": [
            {"log_id": r["log_id"], "date": r["date"], "shift": r["shift"],
             "equipment_id": r["equipment_id"], "downtime_min": int(r["downtime_min"])}
            for r in rows
        ],
    }
    if group_by:
        groups = {}
        for r in rows:
            g = groups.setdefault(r[group_by], {"count": 0, "downtime_min": 0})
            g["count"] += 1
            g["downtime_min"] += int(r["downtime_min"])
        out["groups"] = dict(sorted(groups.items(), key=lambda kv: -kv[1]["downtime_min"]))
    return out


def shift_stats(date_from=None, date_to=None, shift=None, crew=None, group_by=None):
    """Totals and extremes over shift_production_summary.csv (dates YYYY-MM-DD, inclusive).

    group_by: "crew", "shift" or "date" returns per-group totals ranked by actual tonnes,
    so a ranking or a "which crew / which day" question needs no counting by the model.
    """
    rows = [
        r for r in _rows("shift_production_summary.csv")
        if (not date_from or r["date"] >= date_from)
        and (not date_to or r["date"] <= date_to)
        and (not shift or r["shift"] == shift)
        and (not crew or r["crew"] == crew)
    ]
    if not rows:
        return {"file": "shift_production_summary.csv", "shifts": 0}

    def totals(rs):
        actual = sum(int(r["actual_total_t"]) for r in rs)
        plan = sum(int(r["plan_total_t"]) for r in rs)
        delayed = [r for r in rs if int(r["delay_min"]) > 0]
        return {
            "shifts": len(rs),
            "actual_total_t": actual,
            "plan_total_t": plan,
            "pct_of_plan_overall": round(100 * actual / plan, 1),
            "actual_ore_t": sum(int(r["actual_ore_t"]) for r in rs),
            "plan_ore_t": sum(int(r["plan_ore_t"]) for r in rs),
            "actual_waste_t": sum(int(r["actual_waste_t"]) for r in rs),
            "plan_waste_t": sum(int(r["plan_waste_t"]) for r in rs),
            "total_delay_min": sum(int(r["delay_min"]) for r in rs),
            "shifts_with_delay": len(delayed),
            "total_loads": sum(int(r["loads"]) for r in rs),
        }

    out = {"file": "shift_production_summary.csv", **totals(rows)}
    out["pct_of_plan_ore"] = round(100 * out["actual_ore_t"] / out["plan_ore_t"], 1)
    if group_by:
        keys = {"crew": lambda r: r["crew"], "shift": lambda r: r["shift"], "date": lambda r: r["date"]}
        groups = {}
        for r in rows:
            groups.setdefault(keys[group_by](r), []).append(r)
        out["groups"] = dict(sorted(((k, totals(v)) for k, v in groups.items()),
                                    key=lambda kv: -kv[1]["actual_total_t"]))
        return out
    pct = {r["date"] + " " + r["shift"]: float(r["pct_of_plan"]) for r in rows}
    tonnes = {r["date"] + " " + r["shift"]: int(r["actual_total_t"]) for r in rows}
    out.update({
        "avg_pct_of_plan_per_shift": round(sum(pct.values()) / len(pct), 1),
        "best_shift": max(pct, key=pct.get) + f" ({max(pct.values())}%)",
        "worst_shift": min(pct, key=pct.get) + f" ({min(pct.values())}%)",
        "highest_tonnes_shift": max(tonnes, key=tonnes.get) + f" ({max(tonnes.values())} t)",
        "lowest_tonnes_shift": min(tonnes, key=tonnes.get) + f" ({min(tonnes.values())} t)",
        "by_shift": [{"date": r["date"], "shift": r["shift"], "crew": r["crew"],
                      "plan_total_t": int(r["plan_total_t"]),
                      "actual_total_t": int(r["actual_total_t"]), "pct_of_plan": float(r["pct_of_plan"]),
                      "delay_min": int(r["delay_min"]), "loads": int(r["loads"]),
                      "avg_cycle_min": float(r["fleet_avg_cycle_min"])} for r in rows],
    })
    return out


def incident_notes(date_from=None, date_to=None, shift=None, category=None, text=None):
    """Entries from delay_and_incident_notes.docx (DN-01 to DN-19), filtered.

    category: Safety observation, Blasting, Breakdown, Equipment, Weather, Maintenance.
    text: every word must appear in the title or body (case-insensitive), e.g. "conveyor fire".
    count 0 means the notes do not contain that event.
    """
    words = (text or "").lower().split()
    rows = [
        r for r in _rows("incident_notes.csv")
        if (not date_from or r["date"] >= date_from)
        and (not date_to or r["date"] <= date_to)
        and (not shift or r["shift"] == shift)
        and (not category or r["category"] == category)
        and all(w in (r["title"] + " " + r["text"]).lower() for w in words)
    ]
    delays = [int(r["delay_min"]) for r in rows if r["delay_min"]]
    return {
        "file": "delay_and_incident_notes.docx",
        "count": len(rows),
        "total_delay_min": sum(delays) if delays else None,
        "entries": [{k: r[k] for k in ("dn_id", "date", "shift", "time", "category", "title",
                                       "text", "actions", "delay_min") if r[k]} for r in rows],
    }


def open_actions():
    """Actions still open at the end of the period, from the last report (2026-11-14 night shift)."""
    rows = _rows("actions.csv")
    return {
        "file": "2026-11-14_night_shift_report.pdf",
        "as_of": "2026-11-14 night shift, the last report in the period",
        "open_actions": [r for r in rows if r["status"] == "Open"],
        "closed_in_that_report": [r["action_id"] for r in rows if r["status"] == "Closed"],
    }


FUNCTIONS = {"equipment_faults": equipment_faults, "shift_stats": shift_stats,
             "incident_notes": incident_notes, "open_actions": open_actions}

# JSON schemas to hand to the model as function tools.
TOOLS = [
    {
        "type": "function",
        "name": "equipment_faults",
        "description": "Count equipment fault entries and sum downtime minutes from "
                       "equipment_status_log.csv. Use for any count, total or ranking of faults "
                       "or downtime. Columns: equipment_id (e.g. HT-07), fault_code (e.g. GPS-201, "
                       "COM-110, ENG-150, ELE-220, TYR-410, BRK-330, HYD-305, PM-900 = planned "
                       "maintenance), category, date.",
        "parameters": {
            "type": "object",
            "properties": {
                "equipment_id": {"type": "string"},
                "fault_code": {"type": "string"},
                "category": {"type": "string"},
                "date_from": {"type": "string", "description": "YYYY-MM-DD, year is always 2026, e.g. 2026-11-09"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD, year is always 2026, e.g. 2026-11-14"},
                "group_by": {"type": "string", "description": "e.g. equipment_id or category"},
                "equipment_type": {"type": "string", "enum": ["Haul truck", "Shovel"]},
                "unplanned_only": {"type": "boolean",
                                   "description": "true to exclude planned maintenance (PM-900)"},
            },
        },
    },
    {
        "type": "function",
        "name": "shift_stats",
        "description": "Production from shift_production_summary.csv: total, ore and waste tonnes vs "
                       "plan, % of plan, delay minutes, shifts_with_delay (count of shifts with a delay), "
                       "loads, highest/lowest-tonnes shift, plus a by_shift list. Set group_by to crew, "
                       "shift or date to get ranked per-group totals (use it for 'which crew', 'which day').",
        "parameters": {
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "description": "YYYY-MM-DD, year is always 2026, e.g. 2026-11-09"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD, year is always 2026, e.g. 2026-11-14"},
                "shift": {"type": "string", "enum": ["Day", "Night"]},
                "crew": {"type": "string", "description": "e.g. Crew A"},
                "group_by": {"type": "string", "enum": ["crew", "shift", "date"],
                             "description": "per-group totals ranked by tonnes"},
            },
        },
    },
    {
        "type": "function",
        "name": "incident_notes",
        "description": "Search delay_and_incident_notes.docx (DN-01 to DN-19). Use it to count or list "
                       "blasts, safety observations, breakdowns, weather stops and maintenance, to get "
                       "causes and action IDs, and to check whether an event exists at all: "
                       "count 0 means it is not in the notes.",
        "parameters": {
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "description": "YYYY-MM-DD, year is always 2026"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD, year is always 2026"},
                "shift": {"type": "string", "enum": ["Day", "Night"]},
                "category": {"type": "string", "enum": ["Safety observation", "Blasting", "Breakdown",
                                                         "Equipment", "Weather", "Maintenance"]},
                "text": {"type": "string", "description": "words that must all appear, e.g. conveyor fire"},
            },
        },
    },
    {
        "type": "function",
        "name": "open_actions",
        "description": "Actions still open at the end of the period (last report, 2026-11-14 night shift), "
                       "with action IDs and owners.",
        "parameters": {"type": "object", "properties": {}},
    },
]


def call(name, arguments):
    """Run a tool call from the model; arguments is a JSON string or dict. Returns JSON text."""
    args = json.loads(arguments) if isinstance(arguments, str) else arguments
    return json.dumps(FUNCTIONS[name](**args))


if __name__ == "__main__":
    q02 = equipment_faults(equipment_id="HT-07", fault_code="GPS-201")
    assert (q02["count"], q02["total_downtime_min"]) == (17, 244), q02
    print("Q02 ok:", q02["count"], "dropouts,", q02["total_downtime_min"], "min")
    st = shift_stats(date_from="2026-11-01", date_to="2026-11-14")
    assert (st["actual_ore_t"], st["plan_ore_t"], st["pct_of_plan_ore"]) == (538050, 588000, 91.5), st
    assert (st["shifts_with_delay"], st["total_delay_min"], st["actual_total_t"]) == (9, 650, 1425104), st
    crews = list(shift_stats(group_by="crew")["groups"].items())
    assert crews[0][0] == "Crew C" and crews[0][1]["actual_total_t"] == 361431, crews
    assert shift_stats(group_by="date")["groups"]["2026-11-10"]["total_loads"] == 486
    assert st["highest_tonnes_shift"].startswith("2026-11-10 Day")
    print("shift_stats ok: ore 538,050/588,000, 9 delayed shifts, Crew C top")
    print(equipment_faults(fault_code="GPS-201", group_by="equipment_id")["groups"])
    b = incident_notes(category="Blasting")
    assert (b["count"], b["total_delay_min"]) == (5, 285), b
    assert incident_notes(category="Safety observation")["count"] == 5
    assert incident_notes(text="conveyor fire")["count"] == 0
    assert [a["action_id"] for a in open_actions()["open_actions"]] == ["A-03", "A-06", "A-07"]
    assert incident_notes(date_from="2026-11-05", date_to="2026-11-05", shift="Night")["entries"][0]["dn_id"] == "DN-05"
    print("notes ok: 5 blasts / 285 min, 5 safety, no conveyor fire, open A-03 A-06 A-07")
