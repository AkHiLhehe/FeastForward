"""Transparent small-data forecast of posted servings, not actual food surplus."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from math import ceil
from statistics import mean

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
WINDOW = 90
MIN_DAYS = 35
MIN_ACTIVE = 8
HORIZON = 7
MODELS = ("rolling_mean", "weekday_mean")
MODEL_NAMES = {"rolling_mean": "Trailing 28-day mean", "weekday_mean": "Weekday mean with shrinkage"}
MAX_RECORDS = 2000

def local_today():
    return datetime.now(IST).date()

def aggregate(donations, today):
    totals = defaultdict(int)
    listings = defaultdict(int)
    today_servings = 0
    first_allowed = today - timedelta(days=WINDOW)
    for d in donations:
        day = d.created_at.astimezone(IST).date()
        if day == today:
            today_servings += d.servings
        elif first_allowed <= day < today:
            totals[day] += d.servings
            listings[day] += 1
    if not totals:
        return [], today_servings
    first = min(totals)
    return [{"date": (first + timedelta(days=i)).isoformat(),
             "servings": totals.get(first + timedelta(days=i), 0),
             "listings": listings.get(first + timedelta(days=i), 0)}
            for i in range((today-first).days)], today_servings

def predict(history, future_dates, model):
    """Fit only on the supplied past, then predict each future calendar date."""
    recent = history[-28:]
    baseline = mean(row["servings"] for row in recent)
    if model == "rolling_mean":
        return [baseline for _ in future_dates]
    by_weekday = defaultdict(list)
    for row in history[-56:]:
        by_weekday[date.fromisoformat(row["date"]).weekday()].append(row["servings"])
    # One prior observation at pooled mean to stabilize sparse weekday estimates.
    return [(sum(by_weekday[d.weekday()])+baseline)/(len(by_weekday[d.weekday()])+1)
            for d in future_dates]

def evaluate(train, target, model):
    forecast = predict(train,[date.fromisoformat(r["date"]) for r in target],model)
    return [abs(p-r["servings"]) for p,r in zip(forecast,target)]

def quantile(values, p):
    values=sorted(values)
    return values[max(0,min(len(values)-1,ceil(len(values)*p)-1))]

def make_forecast(history, today, today_servings=0, source="live", truncated=False):
    n=len(history)
    active=sum(row["servings"]>0 for row in history)
    result={
        "source":source,"timezone":"Asia/Kolkata","metric":"posted_servings",
        "history":history,"history_days":n,"active_days":active,
        "listed_servings":sum(r["servings"] for r in history),
        "today_posted_servings":today_servings,
        "history_complete":not truncated,"minimum_history_days":MIN_DAYS,
        "minimum_active_days":MIN_ACTIVE,"status":"insufficient_data",
        "forecast":[],"model":None,"evaluation":None,"total_forecast":None,
        "generated_date":today.isoformat(),
    }
    if truncated:
        result["reason"]="History exceeds the demo query limit. Forecast disabled to avoid training on incomplete records."
        return result
    if n<MIN_DAYS or active<MIN_ACTIVE:
        result["reason"]=f"Need at least {MIN_DAYS} completed calendar days since the first listing in the window and {MIN_ACTIVE} days with listings."
        return result
    # Last seven completed days are kept untouched for final evaluation.
    trainval=history[:-HORIZON]
    holdout=history[-HORIZON:]
    scores={}
    residuals={}
    # Non-overlapping seven-day validation blocks, at least 14 prior days.
    origins=list(range(14,len(trainval)-HORIZON+1,HORIZON))
    for model in MODELS:
        errors=[]
        for origin in origins:
            errors.extend(evaluate(trainval[:origin],trainval[origin:origin+HORIZON],model))
        residuals[model]=errors
        scores[model]=mean(errors)
    # Tie favours simpler baseline.
    chosen=min(MODELS,key=lambda m:scores[m])
    held=mean(evaluate(trainval,holdout,chosen))
    held_base=mean(evaluate(trainval,holdout,"rolling_mean"))
    # Absolute error bands from prior validation windows: descriptive, not calibrated probabilities.
    band=quantile(residuals[chosen],.8)
    dates=[today+timedelta(days=i) for i in range(1,HORIZON+1)]
    predictions=predict(history,dates,chosen)
    rows=[{"date":d.isoformat(),"servings":round(p),"lower":max(0,int(p-band)),
            "upper":ceil(p+band)} for d,p in zip(dates,predictions)]
    result.update(status="forecast_ready",reason=None,forecast=rows,
        model={"id":chosen,"label":MODEL_NAMES[chosen]},
        total_forecast=sum(r["servings"] for r in rows),
        evaluation={
            "validation_days":len(origins)*HORIZON,
            "validation_windows":len(origins),
            "validation_mae":{m:round(v,2) for m,v in scores.items()},
            "holdout_days":HORIZON,"holdout_start":holdout[0]["date"],
            "holdout_end":holdout[-1]["date"],
            "holdout_mae":round(held,2),"baseline_holdout_mae":round(held_base,2),
            "error_band":round(band,2),
        })
    return result

def demo_history(today):
    """Deterministic synthetic scenario, never inserted into the database."""
    pattern=[60,35,70,40,100,160,120]
    rows=[]
    for i in range(70):
        d=today-timedelta(days=70-i)
        # Deterministic small variations, including zeros; no random or real data.
        noise=((i*17+11)%31)-15
        servings=0 if i%13==0 else max(0,pattern[d.weekday()]+noise)
        rows.append({"date":d.isoformat(),"servings":servings,"listings":int(servings>0)})
    return rows
