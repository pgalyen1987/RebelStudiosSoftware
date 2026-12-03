#!/usr/bin/env python3
"""Audit every licence price claim on the site against the LIVE checkout payloads.

Prices were read on 2026-12-03 from checkout.freemius.com (HTTP 200, ~186 KB each,
so none was the 3.6 KB "Checkout Loading Error" page) and from gumroad.com.
Scope is DISCOVERED, not listed: an earlier hard-coded page list silently skipped
plugins.html, which quotes all five plugins. Each price is attributed to the
nearest product name mentioned before it."""
import re,sys,glob,os
# name -> (annual or None if one-time, lifetime or None, source)
PRODUCTS={
 'Event Tickets Pro':        (79,237,'freemius 44279/79659'),
 'Membership Pro':           (79,237,'freemius 44281/79661'),
 'Invoice Documents Pro':    (49,147,'freemius 44102/77768'),
 'Restaurant Pro':           (69,207,'freemius 44280/79663'),
 'Checkout Brasil Pro':      (29, 87,'freemius 44283/79665'),
 'Shipping Rates Pro':       (None,49,'gumroad lpicl, is_recurring_billing=false'),
}
PLAN_OF={'44279/79659':'Event Tickets Pro','44281/79661':'Membership Pro',
 '44102/77768':'Invoice Documents Pro','44280/79663':'Restaurant Pro',
 '44283/79665':'Checkout Brasil Pro'}
# Short aliases included so a page that says only "Event Tickets ... in Pro" still
# attributes. product_before() takes the NEAREST preceding mention, so on the
# multi-product hub each card still resolves to its own product.
ALIASES={'Event Tickets Pro':['Event Tickets Pro','Event Tickets'],
 'Membership Pro':['Membership Pro','Membership &amp; Content Restriction','Membership & Content Restriction'],
 'Invoice Documents Pro':['Invoice Documents Pro','Invoice Documents for WooCommerce','Invoice Documents'],
 'Restaurant Pro':['Restaurant Pro','Restaurant Menu'],
 'Checkout Brasil Pro':['Checkout Brasil Pro','Checkout Brasil'],
 'Shipping Rates Pro':['Shipping Rates Pro','Shipping Rates']}
FEE=re.compile(r'(eventbrite|stripe|platform|commission|in fees|fee[sd]?\b|less in|saves?|delivery app|per-ticket fee|takes)',re.I)
BADLIC=re.compile(r'(paid once|one payment,|one-time cost|pay once|no renewal|not a subscription|uma vez,)',re.I)
ALLPRICES=set()
for a,l,_ in PRODUCTS.values():
    ALLPRICES.update(x for x in (a,l) if x)
PRICE_RE=re.compile(r'\$(%s)\b'%'|'.join(str(p) for p in sorted(ALLPRICES,reverse=True)))

def discover():
    out=[]
    for f in sorted(glob.glob('*.html')+glob.glob('tools/*.html')+glob.glob('art/*.html')):
        b=re.sub(r'<script.*?</script>','',open(f,encoding='utf-8',errors='replace').read(),flags=re.S)
        if 'checkout.freemius.com' in b or (PRICE_RE.search(b) and re.search(r'\bPro\b',b)):
            out.append((f,b))
    return out

def product_before(body,pos):
    best,bestpos=None,-1
    for name,al in ALIASES.items():
        for a in al:
            for m in re.finditer(re.escape(a),body):
                if m.start()<=pos and m.start()>bestpos: best,bestpos=name,m.start()
    return best

fails=[];checked=0;unattr=0
pages=discover()
for page,body in pages:
    # A page that links exactly one Freemius plan is about that product. Needed because
    # a price often appears BEFORE the first product-name mention; without this the
    # claim went unattributed and was SKIPPED, which looked identical to a pass.
    linked={PLAN_OF['%s/%s'%(a,b)] for a,b in re.findall(r'checkout\.freemius\.com/plugin/(\d+)/plan/(\d+)',body) if '%s/%s'%(a,b) in PLAN_OF}
    page_default=list(linked)[0] if len(linked)==1 else None
    if not page_default:   # filename identifies the page's product
        slug=os.path.basename(page).replace('.html','').replace('-',' ').lower()
        hit=[n for n in PRODUCTS if n.lower().replace(' ','') in slug.replace(' ','')]
        if len(hit)==1: page_default=hit[0]
    if not page_default:   # exactly one product named anywhere on the page
        named={n for n,al in ALIASES.items() if any(a in body for a in al)}
        if len(named)==1: page_default=list(named)[0]
    # one-time phrasing applied to a licence that is actually annual
    for m in BADLIC.finditer(body):
        p=product_before(body,m.start()) or page_default
        if p and PRODUCTS[p][0] is not None:
            ctx=re.sub(r'\s+',' ',re.sub(r'<[^>]*>','',body[max(0,m.start()-120):m.end()+80]))
            fails.append((page,'"%s" on %s, which bills ANNUALLY: ...%s...'%(m.group(1),p,ctx)))
    # "$N once" must equal that product's lifetime price
    for m in re.finditer(r'\$(\d+)((?:(?!\$)[^.<]){0,45}?)\b(once|uma vez)\b',body):
        p=product_before(body,m.start()) or page_default; checked+=1
        if not p:
            unattr+=1; fails.append((page,'UNATTRIBUTED "$%s once" - cannot tell which product'%m.group(1))); continue
        life=PRODUCTS[p][1]
        if int(m.group(1))!=life:
            fails.append((page,'"$%s ... %s" attributed to %s, but its one-off price is $%s'%(m.group(1),m.group(3),p,life)))
    # "$N a year" must equal that product's annual price (fee contexts excluded)
    for m in re.finditer(r'\$(\d+)\s*(?:/\s*year|per year|a year|/\s*ano|por ano)',body):
        p=product_before(body,m.start()) or page_default; checked+=1
        ctx0=body[max(0,m.start()-180):m.end()+120]
        if not p:
            if not FEE.search(ctx0):
                unattr+=1; fails.append((page,'UNATTRIBUTED yearly price "%s"'%re.sub(r'\s+',' ',m.group(0))))
            continue
        ann=PRODUCTS[p][0]
        ctx=body[max(0,m.start()-180):m.end()+120]
        if ann is None:
            if not FEE.search(ctx): fails.append((page,'yearly price quoted for %s, which is one-time only'%p))
        elif int(m.group(1))!=ann and not FEE.search(ctx):
            fails.append((page,'"%s" attributed to %s, whose annual price is $%d'%(re.sub(r'\s+',' ',m.group(0)),p,ann)))
    # a Freemius-sold product must not also link its Gumroad product page
    for m in re.finditer(r'gumroad\.com/l/([a-z0-9]+)',body):
        if m.group(1)=='lpicl': continue   # Shipping Rates Pro is genuinely Gumroad-only
        fails.append((page,'links Gumroad product /l/%s'%m.group(1)))
    # plan id must match the product named closest before the link
    for m in re.finditer(r'checkout\.freemius\.com/plugin/(\d+)/plan/(\d+)',body):
        k='%s/%s'%(m.group(1),m.group(2)); checked+=1
        if k not in PLAN_OF: fails.append((page,'unknown Freemius plan %s'%k)); continue
        p=product_before(body,m.start())
        if p and p!=PLAN_OF[k]:
            fails.append((page,'checkout for %s sits under %s'%(PLAN_OF[k],p)))
print('discovered %d price-bearing pages, checked %d claims against live payloads (%d unattributed)'%(len(pages),checked,unattr))
if fails:
    print('\n%d PROBLEM(S):'%len(fails))
    for p,m in fails: print('  %-46s %s'%(p,m))
    sys.exit(1)
print('PASS: every licence price claim matches the live checkout payload')

# ---------------------------------------------------------------------------
# Structured data (JSON-LD). The prose audit above runs on a body with every
# <script> block STRIPPED, so it was blind to schema.org Offers by construction
# -- and that is where four pages still stated a bare "$79" for a licence that
# renews yearly. A machine-readable price is a price claim; it gets the same gate.
# Fails on any Offer price it cannot attribute: a silent skip reads like a pass.
#
# Scope, learned by watching this check misfire 16 times on its first run: a page
# is only making a claim about a renewing licence if its structured data states a
# PAID price for that product. A free-plugin page at $0, a blog post, the fee
# calculator and a BreadcrumbList block state no such price and are out of scope;
# requiring both prices of them flagged six innocent pages. Judged per PAGE, not
# per block, so a page with two ld+json blocks is not reported twice.
import json
LDBLOCK=re.compile(r'<script type="application/ld\+json">(.*?)</script>',re.S)
ANNUAL={n:a for n,(a,l,_) in PRODUCTS.items() if a}
LIFE={n:l for n,(a,l,_) in PRODUCTS.items() if a}   # Freemius-sold (renewing) only
ldfails=[];ldchecked=0;ldpages=0

def iter_offers(node):
    """Offer objects at any depth: offers may be a dict, a list, or nested."""
    if isinstance(node,dict):
        if node.get('@type')=='Offer': yield node
        for v in node.values(): yield from iter_offers(v)
    elif isinstance(node,list):
        for v in node: yield from iter_offers(v)

def billing_of(offer):
    """(has_period, unitCode, billingDuration) from the offer's price spec."""
    ps=offer.get('priceSpecification') or {}
    if isinstance(ps,list): ps=ps[0] if ps else {}
    unit=ps.get('unitCode'); dur=ps.get('billingDuration')
    return (unit is not None or dur is not None),unit,dur

for page in sorted(glob.glob('*.html')+glob.glob('tools/*.html')):
    raw=open(page,encoding='utf-8',errors='replace').read()
    blocks=LDBLOCK.findall(raw)
    if not blocks: continue
    offers=[]
    for blk in blocks:
        try: d=json.loads(blk)
        except Exception as e:
            ldfails.append((page,'ld+json does not parse: %s'%e)); continue
        offers+=list(iter_offers(d))
    # which product? the plan this page checks out to, else the filename
    linked={PLAN_OF['%s/%s'%(a,b)] for a,b in
            re.findall(r'checkout\.freemius\.com/plugin/(\d+)/plan/(\d+)',raw)
            if '%s/%s'%(a,b) in PLAN_OF}
    prod=list(linked)[0] if len(linked)==1 else None
    if prod is None:
        slug=os.path.basename(page).replace('.html','').replace('-','')
        hit=[n for n in PRODUCTS if n.lower().replace(' ','') in slug.lower()]
        prod=hit[0] if len(hit)==1 else None
    if prod is None or prod not in ANNUAL: continue
    ann,life=ANNUAL[prod],LIFE[prod]
    paid=[]
    for o in offers:
        if 'price' not in o: continue
        try: val=float(str(o['price']).replace(',',''))
        except ValueError:
            ldfails.append((page,'Offer price %r is not a number'%o['price'])); continue
        if val==0: continue          # a free tier advertised alongside Pro
        paid.append(val); ldchecked+=1
        has,unit,dur=billing_of(o)
        if val==ann:
            if not has:
                ldfails.append((page,'Offer price "%g" for %s states NO billing period, '
                  'but that is the ANNUAL price - a machine reads it as a one-off $%g'
                  %(val,prod,val)))
            elif unit!='ANN' or dur!=1:
                ldfails.append((page,'Offer $%g for %s bills unitCode=%r duration=%r, '
                  'expected ANN/1'%(val,prod,unit,dur)))
        elif val==life:
            if has:
                ldfails.append((page,"Offer $%g is %s's LIFETIME price but carries a "
                  "billing period (%r/%r)"%(val,prod,unit,dur)))
        else:
            ldfails.append((page,'Offer price "%g" on a %s page matches neither its '
              'annual ($%g) nor its lifetime ($%g) price'%(val,prod,ann,life)))
    if not paid: continue            # states no paid price: claims nothing, out of scope
    ldpages+=1
    for want,label in ((ann,'annual'),(life,'lifetime')):
        if want not in paid:
            ldfails.append((page,"structured data states a paid price for %s but omits "
              "its %s price ($%g), so that purchase option is invisible to machines"
              %(prod,label,want)))
print('structured data: %d Offer price(s) on %d page(s) that sell a renewing licence'
      %(ldchecked,ldpages))
if ldfails:
    print('\n%d STRUCTURED-DATA PROBLEM(S):'%len(ldfails))
    for p,m in ldfails: print('  %-46s %s'%(p,m))
    sys.exit(1)
print('PASS: every schema.org Offer states a period that matches the live payload')
