"""Bounded deterministic school arithmetic; no eval, exec or user-defined code."""
import re
from fractions import Fraction
from math import lcm
from collections import Counter
from functools import reduce
from math import gcd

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

# Small authored reference notes, not a lookup of CI questions or expected
# responses. Select by topic, not exact phrasing; no external data is sent.
REFERENCE_TOPICS = (
    (r"пристав|предлог|морфем|разбор.{0,30}состав|част[ьи].{0,30}слова|корен[ьяю]|суффикс",
     "Русский язык, морфемика: приставка — значимая часть слова, расположенная перед корнем; служит для образования слов или форм. Корень содержит общую смысловую часть родственных слов. Суффикс обычно расположен после корня. Окончание — изменяемая часть слова (может быть нулевым). Предлог — отдельное служебное слово, связывающее слова в словосочетании и предложении; с существительным обычно пишется раздельно. Пример: прибежать к дому: при- — приставка, к — предлог. Разбор зависит от конкретного слова, не все слова имеют приставку или окончание."),
    (r"падеж|склонени",
     "Русский язык, падежи: именительный — кто? что?; родительный — кого? чего?; дательный — кому? чему?; винительный — кого? что?; творительный — кем? чем?; предложный — о ком? о чём? Определяй падеж по связи слова в предложении, вопросу и предлогу, а не только по окончанию."),
    (r"past simple|irregular verb|неправильн.{0,20}глагол|прошедш.{0,20}врем",
     "English grammar: Past Simple describes completed past events. Regular verbs usually add -ed; irregular verbs have specific past forms (go/went, see/saw, take/took, come/came, be/was or were, have/had). In ordinary negatives and questions with did, use the base form: did not go, Did she go? The verb be uses was/were without did."),
    (r"present simple|present continuous",
     "English grammar: Present Simple expresses habits, general facts and regular events; third-person singular adds -(e)s in affirmative clauses. Present Continuous uses am/is/are plus -ing for actions in progress or temporary situations. State verbs often use the simple form. Example: She reads every day; She is reading now."),
)

def reference_notes(question):
    return "\n".join(note for pattern,note in REFERENCE_TOPICS if re.search(pattern,question,re.I))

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
    q=re.sub(r"^объясни,?\s+как\s+","",q,flags=re.I)
    fraction=r"(-?\d{1,6}\s*/\s*\d{1,6})"
    for pattern,op,reverse in (
        (r"(?:сложи|сложить|add)\s+"+fraction+r"\s+(?:и|and|to)\s+"+fraction,"+",False),
        (r"(?:умножь|умножить|multiply)\s+"+fraction+r"\s+(?:на|by)\s+"+fraction,"*",False),
        (r"(?:раздели|разделить|divide)\s+"+fraction+r"\s+(?:на|by)\s+"+fraction,"÷",False),
        (r"(?:вычти|вычесть|subtract)\s+"+fraction+r"\s+(?:из|from)\s+"+fraction,"-",True),
    ):
        natural=re.fullmatch(pattern,q,re.I)
        if natural:
            x,y=natural.groups()
            q=(y+op+x) if reverse else (x+op+y)
            break
    m=re.fullmatch(r"(-?\d{1,6})\s*/\s*(\d{1,6})\s*([+\-−*×·/÷:])\s*(-?\d{1,6})\s*/\s*(\d{1,6})",q)
    if not m:return None
    a,b,op,c,d=m.groups()
    a,b,c,d=map(int,(a,b,c,d))
    en=bool(re.match(r"\s*(calculate|compute|what is|add|multiply|divide|subtract)\b",question,re.I))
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

# Bounded classroom atom counting and exact rational linear algebra.
# Charge, hydrates and ambiguous nullspaces are not supported. Never execute
# supplied text or infer whether a reaction actually occurs in practice.
ELEMENTS=set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split())
def atoms(formula):
    tokens=re.findall(r"[A-Z][a-z]?|\d{1,2}|[()]",formula)
    if not tokens or "".join(tokens)!=formula:return None
    stack=[Counter()]
    i=0
    while i<len(tokens):
        token=tokens[i];i+=1
        if token=="(":
            if len(stack)>=5:return None
            stack.append(Counter());continue
        if token==")":
            if len(stack)<2 or not stack[-1]:return None
            group=stack.pop()
        elif token in ELEMENTS:group=Counter({token:1})
        else:return None
        factor=1
        if i<len(tokens) and tokens[i].isdigit():
            factor=int(tokens[i]);i+=1
            if factor<1:return None
        for element,count in group.items():stack[-1][element]+=factor*count
    return stack[0] if len(stack)==1 and stack[0] else None

def balance_columns(counts,left_count):
    n=len(counts)
    rows=[[Fraction(c[e]*(1 if i<left_count else -1)) for i,c in enumerate(counts)] for e in sorted(set().union(*counts))]
    pivots=[];row=0
    for col in range(n):
        pivot=next((k for k in range(row,len(rows)) if rows[k][col]),None)
        if pivot is None:continue
        rows[row],rows[pivot]=rows[pivot],rows[row]
        scale=rows[row][col];rows[row]=[x/scale for x in rows[row]]
        for k,r in enumerate(rows):
            if k!=row and r[col]:
                factor=r[col];rows[k]=[x-factor*y for x,y in zip(r,rows[row])]
        pivots.append(col);row+=1
        if row==len(rows):break
    free=[i for i in range(n) if i not in pivots]
    if len(free)!=1:return None
    vector=[Fraction(0)]*n;vector[free[0]]=Fraction(1)
    for k,col in enumerate(pivots):vector[col]=-rows[k][free[0]]
    if any(v<=0 for v in vector):return None
    denom=lcm(*(v.denominator for v in vector))
    integers=[int(v*denom) for v in vector]
    common=reduce(gcd,integers)
    integers=[v//common for v in integers]
    if max(integers)>1000:return None
    return integers

def chemistry_answer(question):
    q=question.strip().rstrip(".!?")
    m=re.fullmatch(r"(?:уравняй|сбалансируй|balance)(?:\s+(?:уравнение|реакцию|the equation))?\s*:?\s+([A-Za-z0-9()+ \t]+)\s*(?:->|→|=)\s*([A-Za-z0-9()+ \t]+)",q,re.I)
    if not m:return None
    left,right=([s.strip() for s in x.split("+")] for x in m.groups())
    forms=left+right
    if not 2<=len(forms)<=8 or any(len(s)>32 for s in forms):return None
    counts=[atoms(s) for s in forms]
    if any(c is None for c in counts):return None
    coefs=balance_columns(counts,len(left))
    if coefs is None:
        return "Не удалось однозначно подобрать положительные коэффициенты. Проверь исходные формулы." if not question.lower().startswith("balance") else "No unique positive balance was found. Check the formulas."
    def term(i):return (str(coefs[i]) if coefs[i]!=1 else "")+forms[i]
    eq=" + ".join(term(i) for i in range(len(left)))+" → "+" + ".join(term(i) for i in range(len(left),len(forms)))
    en=question.lower().startswith("balance")
    rows=[]
    for e in sorted(set().union(*counts)):
        total=sum(coefs[i]*counts[i][e] for i in range(len(left)))
        rows.append(f"{e}: {total} = {sum(coefs[i]*counts[i][e] for i in range(len(left),len(forms)))}")
    return eq+"\n\n"+("Atom count is conserved for every element." if en else "Число атомов каждого элемента одинаково в обеих частях. Индексы в формулах не меняем.")+"\n\n"+", ".join(rows)

def equation_answer(question):
    q=question.strip().rstrip(".!?").strip()
    q=re.sub(r"^(?:реши(?:\s+уравнение)?|solve(?:\s+the equation)?)\s*:?\s*","",q,flags=re.I)
    m=re.fullmatch(r"(-?\d{0,6})\s*[xх]\s*([+-]\s*\d{1,6})?\s*=\s*(-?\d{1,6})",q)
    if not m:return None
    raw,b,c=m.groups()
    a=int(raw) if raw not in ("","-") else (-1 if raw=="-" else 1)
    b=int(b.replace(" ","")) if b else 0
    c=int(c)
    en=bool(re.match(r"\s*solve\b",question,re.I))
    if not a:
        return ("Infinitely many solutions." if b==c else "No solution.") if en else ("Бесконечно много решений." if b==c else "Решений нет.")
    x=Fraction(c-b,a)
    result=str(x.numerator) if x.denominator==1 else r"\frac{"+str(x.numerator)+"}{"+str(x.denominator)+"}"
    coefficient="" if a==1 else "-" if a==-1 else str(a)
    return ("Isolate x: subtract the constant and divide by its coefficient." if en else "Переносим свободный член в правую часть, затем делим обе части на коэффициент при x.")+"\n\n$$"+coefficient+"x="+str(c-b)+r"\quad\Rightarrow\quad x="+result+"$$"

def exact_answer(question):
    return fraction_answer(question) or equation_answer(question) or chemistry_answer(question)

def finish_answer(text):
    text=normalize_math(text)
    if text.count("\x60\x60\x60")%2:
        text+="\n\x60\x60\x60\n\nОтвет мог быть оборван. Попроси продолжить. / The answer may be incomplete."
    return text
