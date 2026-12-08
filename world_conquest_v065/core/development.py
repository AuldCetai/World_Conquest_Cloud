"""Monthly province development rules and exact, read-only projections."""
import math

def growth_rate(kind,focus,budget):return (.018+max(0,min(100,budget))*.00055)*(2.2 if kind==focus else .22)
def project(level,progress,kind,focus,budget,months):
    rate=growth_rate(kind,focus,budget);level=int(level);progress=float(progress)
    for _ in range(months):
        if level>=10:break
        progress+=rate
        if progress>=1:progress-=1;level=min(10,level+1)
    return level,progress

def describe(record,kind,budget):
    level=record.get('development',{}).get(kind,0);progress=record.get('development_progress',{}).get(kind,0.);focus=record.get('development_focus','Agriculture');rate=growth_rate(kind,focus,budget)
    if level>=10:return f'{kind}:10/10 (maximum). No further growth.'
    eta=max(1,math.ceil((1-progress)/rate-1e-9));three=project(level,progress,kind,focus,budget,3);year=project(level,progress,kind,focus,budget,12)
    return (f'{kind}: {level}/10; progress {progress:.1%}\nMonthly growth: +{rate:.2%} of a level ({"focused" if kind==focus else "unfocused"}; spending {budget}%).\nNext level in {eta} monthly updates.\nProjected 3 months: {three[0]}/10 +{three[1]:.1%}\nProjected 12 months: {year[0]}/10 +{year[1]:.1%}\nAssumes unchanged owner, spending and focus; monthly economy cadence.')
