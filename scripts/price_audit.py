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
