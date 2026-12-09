"""Bounded deterministic school arithmetic; no eval, exec or user-defined code."""
import re
from fractions import Fraction
from math import lcm
from collections import Counter
from itertools import product

SUBJECT_RULES = (
    "Для математики различай сложение, вычитание, умножение и деление дробей. "
    "Проверяй каждый знак равенства, сокращай дроби. Для формул используй $...$ или $$...$$ "
    "и буквальные команды \\frac, \\times, \\div; не пиши голые imes или rac. "
    "В химии сохраняй число атомов каждого элемента, меняй коэффициенты, не индексы формул. "
    "Не давай опасных практических инструкций. В географии отличай государство, столицу, регион и материк. "
    "В русском языке объясняй правило, приводи корректные примеры и исключения. "
    "В английском объясняй грамматику и проверяй перевод, сохраняй язык задания. "
    "Сначала дай основной ответ; завершай объяснение в пределах доступной длины. "
    "Если не уверен в факте или вычислении, прямо скажи об этом."
)

def normalize_math(text):
    # Only repair control characters and known damaged TeX commands INSIDE
    # delimited math. Never reinterpret ordinary prose, file paths or code.
    def repair(m):
        s=m.group(0)
        s=s.replace("\t"+"imes",r"\times").replace("\f"+"rac",r"\frac")
        s=re.sub(r"(?<=\d)imes(?=\s*\d)",lambda _:r" \times ",s)
        s=re.sub(r"(?<![A-Za-z\\])rac(?=\{)",lambda _:r"\frac",s)
        return s
    parts=re.split(r"(\x60\x60\x60[\s\S]*?(?:\x60\x60\x60|$)|\x60[^\x60\n]*\x60)",text)
    for i in range(0,len(parts),2):
        parts[i]=re.sub(r"\$\$[\s\S]*?\$\$|(?<!\$)\$[^$\n]+\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]",repair,parts[i])
    return "".join(parts)

def fraction_answer(question):
    # Match only an entire simple explicit exercise. Do not solve an expression
    # extracted from arbitrary prose, code, units, or a more complicated task.
    q=question.strip().rstrip(".!?").strip()
    q=re.sub(r"^(?:(?:вычисли|реши|найди|calculate|compute|what is|сколько будет)\s*:?\s*)", "", q,flags=re.I)
    m=re.fullmatch(r"(-?\d{1,6})\s*/\s*(\d{1,6})\s*([+\-−*×·/÷:])\s*(-?\d{1,6})\s*/\s*(\d{1,6})",q)
    if not m:return None
    a,b,op,c,d=m.groups()
    a,b,c,d=map(int,(a,b,c,d))
    en=bool(re.search(r"[a-z]",question,re.I))
    if not b or not d or (op in "/÷:" and not c):return "Division by zero is undefined." if en else "Деление на ноль не определено."
    x,y=Fraction(a,b),Fraction(c,d)
    def tex(n,d):return str(n) if d==1 else r"\frac{"+str(n)+"}{"+str(d)+"}"
    left,right=tex(a,b),tex(c,d)
    if op in "+-−":
        denom=lcm(b,d);u=a*(denom//b);v=c*(denom//d)
        sign="+" if op=="+" else "-"
        res=x+y if sign=="+" else x-y
        rule="Use a common denominator, then combine the numerators." if en else "Приведём дроби к общему знаменателю, затем выполним действие с числителями."
        steps=left+sign+right+"="+tex(u,denom)+sign+tex(v,denom)+"="+tex(u+v if sign=="+" else u-v,denom)
    elif op in "*×·":
        res=x*y
        rule="Multiply numerators and denominators." if en else "Умножаем числители и знаменатели. Общий знаменатель не нужен."
        steps=left+r"\times "+right+"="+tex(a*c,b*d)
    else:
        res=x/y
        rule="Multiply by the reciprocal of the second fraction." if en else "Переворачиваем вторую дробь и умножаем."
        steps=left+r"\div "+right+"="+left+r"\times "+tex(d,c)+"="+tex(a*d,b*c)
    final=tex(res.numerator,res.denominator)
    if not steps.endswith("="+final):steps+="="+final
    return rule+"\n\n$$"+steps+"$$"

# Limited classroom atom counting; only simple formulas, no reactions with
# charge, hydrates or parentheses yet. Bounded exhaustive search is exact
# within the supported coefficient range. Never executes supplied text.
ELEMENTS=set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split())
def atoms(formula):
    tokens=re.findall(r"([A-Z][a-z]?)([0-9]{0,2})",formula)
    if not tokens or "".join(a+b for a,b in tokens)!=formula:return None
    result=Counter()
    for element,n in tokens:
        if element not in ELEMENTS or n=="0":return None
        result[element]+=int(n or 1)
    return result

def chemistry_answer(question):
    q=question.strip().rstrip(".!?")
    m=re.fullmatch(r"(?:уравняй|сбалансируй|balance)(?:\s+(?:уравнение|реакцию|the equation))?\s*:?\s+([A-Za-z0-9+ \t]+)\s*(?:->|→|=)\s*([A-Za-z0-9+ \t]+)",q,re.I)
    if not m:return None
    left,right=([s.strip() for s in x.split("+")] for x in m.groups())
    forms=left+right
    if not 2<=len(forms)<=4 or any(len(s)>24 for s in forms):return None
    counts=[atoms(s) for s in forms]
    if any(c is None for c in counts):return None
    elems=set().union(*counts)
    for coefs in product(range(1,9),repeat=len(forms)):
        if all(sum(coefs[i]*counts[i][e]*(1 if i<len(left) else -1) for i in range(len(forms)))==0 for e in elems):
            def term(i):return (str(coefs[i]) if coefs[i]!=1 else "")+forms[i]
            eq=" + ".join(term(i) for i in range(len(left)))+" → "+" + ".join(term(i) for i in range(len(left),len(forms)))
            en=question.lower().startswith("balance")
            return eq+"\n\n"+("Atom count is conserved for every element." if en else "Число атомов каждого элемента одинаково в обеих частях. Индексы в формулах не меняем.")
    return None

def exact_answer(question):
    return fraction_answer(question) or chemistry_answer(question)

def finish_answer(text):
    text=normalize_math(text)
    if text.count("\x60\x60\x60")%2:
        text+="\n\x60\x60\x60\n\nОтвет мог быть оборван. Попроси продолжить. / The answer may be incomplete."
    return text
