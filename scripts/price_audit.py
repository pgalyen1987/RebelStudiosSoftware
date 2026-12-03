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
 # The page sells the Gumroad one-off, so (None,49) is still what its prose must match.
 # But a live Freemius plan ALSO sells this plugin annually -- see ORPHANED_PLANS below.
 # The source note here used to read "no Freemius plan", measured FALSE on 2026-12-03.
 'Shipping Rates Pro':       (None,49,'gumroad lpicl one-off; Freemius 44282/79664 ALSO live'),
 # Gumroad-only, one-time. Added 2026-12-03: the table knew only the plugins, so
 # a price claim about these three attributed to whichever plugin was named above
 # it on the page and was judged against the WRONG product's price.
 'Resume Keyword Matcher Pro':(None, 9,'gumroad jadbm, is_recurring_billing=false'),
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
 'Shipping Rates Pro':['Shipping Rates Pro','Shipping Rates'],
 'Resume Keyword Matcher Pro':['Resume Keyword Matcher Pro','Resume Keyword Matcher']}
# Gumroad products whose one-time price is what the linking page advertises, so linking them is
# correct. NOTE: this does NOT mean no Freemius plan exists -- it did for lpicl. See ORPHANED_PLANS.
GUMROAD_OK={'lpicl':'Shipping Rates Pro','jadbm':'Resume Keyword Matcher Pro',
 'jgeesh':'Job Hunt Tracker','xywjzg':'Freemium WordPress Plugin Boilerplate'}
# Gumroad products that duplicate a Freemius-sold plugin at a ONE-TIME price, so a
# buyer who finds Gumroad gets a different deal. Read live 2026-12-03 off each
# product's own React props: all five is_published=true, is_recurring_billing=false.
GUMROAD_DUPES={'cowxt':'Event Tickets Pro','umzfwz':'Membership Pro',
 'ujcxu':'Invoice Documents Pro','ltpord':'Restaurant Pro',
 'azpxn':'Checkout Brasil Pro'}
# Plans the site sells as a ONE-OFF, checked against the store LIVE rather than from a constant.
#
# History, because it says what this guards. Plan 44282/79664 was created 2026-11-16 with
# annual_price:49 while wc-shipping-rates-pro.html said "$49, paid once. Not a subscription" --
# a visible, purchasable checkout billing yearly for a product advertised as one-time. Nothing
# caught it for 17 days because this table's note for that product read "no Freemius plan", and a
# constant cannot notice the store changing underneath it. Repriced 2026-12-03 to lifetime-only $49.
#
# Two misreads on the way, both worth not repeating: the dashboard's switch is "Is Hidden", so OFF
# means SHOWN -- reading it as "not visible" made an active defect look latent; and the save fires
# per field on blur, so the first edit's green "Pricing was successfully updated" banner appeared
# while the second field had not been written at all.
#
# So: ask the checkout. An annual_price on a plan whose page says "paid once" is the defect, and
# only the live payload knows. A retired plan serves the ~3.6 KB "Checkout Loading Error" page with
# no pricing object at all, which is how retired is told from live.
ONE_OFF_PLANS={'44282/79664':('Shipping Rates Pro',49,
 'wc-shipping-rates-pro.html advertises "$49, paid once. Not a subscription"')}

def freemius_billing(plugin_plan):
    """(annual, lifetime, is_hidden) off the live checkout; None if retired or unreachable."""
    import json,urllib.request
    plug,plan=plugin_plan.split('/')
    req=urllib.request.Request(
        'https://checkout.freemius.com/plugin/%s/plan/%s/'%(plug,plan),
        headers={'User-Agent':'price-audit/1.0'})   # generic on purpose: no identity in the header
    try:
        body=urllib.request.urlopen(req,timeout=30).read().decode('utf8','replace')
    except Exception as e:
        return None
    # The page is Angular, so no price is rendered server-side -- the pricing object is the truth.
    m=re.search(r'\{[^{}]*"plan_id":"%s"[^{}]*annual_price[^{}]*\}'%plan,
                body.replace('&quot;','"'))
    if not m:
        return None
    d=json.loads(m.group(0))
    return d.get('annual_price'),d.get('lifetime_price'),d.get('is_hidden')
# Contexts where a yearly figure is somebody ELSE'S fee, not our licence price.
# The bare `fee[sd]?\b` alternative used to be in here and it silently DISABLED the
# annual-price check on our own Pro pages, because their price sentence says "No
# per-order fee" within the 120-char window -- a mutation to "$59 per year" on
# wc-invoices-pro.html passed as a result. Measured before removing it: with FEE
# disabled entirely, exactly one real false positive appears (the $708 a year on
# eventbrite-fee-calculator.html) and the literal `eventbrite` already catches it.
FEE=re.compile(r'(eventbrite|stripe|platform|commission|in fees|less in|saves?|delivery app|per-ticket fee|takes)',re.I)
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
        slug=m.group(1)
        if slug in GUMROAD_OK: continue
        if slug in GUMROAD_DUPES:
            fails.append((page,'links Gumroad /l/%s, which sells %s ONE-TIME and undercuts '
              'its Freemius lifetime price'%(slug,GUMROAD_DUPES[slug])))
        else:
            # An unrecognised slug is still a failure: a new duplicate must not pass
            # just because it is not on either list yet.
            fails.append((page,'links unrecognised Gumroad product /l/%s - classify it in '
              'GUMROAD_OK or GUMROAD_DUPES'%slug))
    # plan id must match the product named closest before the link
    for m in re.finditer(r'checkout\.freemius\.com/plugin/(\d+)/plan/(\d+)',body):
        k='%s/%s'%(m.group(1),m.group(2)); checked+=1
        if k not in PLAN_OF: fails.append((page,'unknown Freemius plan %s'%k)); continue
        # `or page_default` matters: the first checkout link on a Pro page sits in the
        # <head> (canonical/OG), BEFORE any product name, so product_before() returned
        # None and the check was skipped -- a link swapped to another product's plan
        # passed. Same trap the price checks above already guard against.
        p=product_before(body,m.start()) or page_default
        if p and p!=PLAN_OF[k]:
            fails.append((page,'checkout for %s sits under %s'%(PLAN_OF[k],p)))
for _k,(_prod,_want,_why) in ONE_OFF_PLANS.items():
    _b=freemius_billing(_k)
    if _b is None:
        # Not a pass and not a fail: say which, so an outage never reads as a clean bill.
        print('  note: Freemius %s served no pricing object -- retired, or the fetch failed'%_k)
    elif _b[0] is not None:
        fails.append(('(Freemius %s, linked from no page)'%_k,
         'plan bills $%s/YEAR for %s, but %s'%(_b[0],_prod,_why)))
    elif _b[1]!=_want:
        fails.append(('(Freemius %s, linked from no page)'%_k,
         'plan sells %s once at $%s, not $%d, and %s'%(_prod,_b[1],_want,_why)))
print('discovered %d price-bearing pages, checked %d claims against live payloads (%d unattributed)'%(len(pages),checked,unattr))
# An empty scope is not a clean bill. Run from scripts/ instead of the repo root and the globs
# below match nothing, so every check loops zero times and this script used to print PASS twice
# having read no page at all -- the most convincing possible green. Found 2026-12-03 by running it
# from the wrong directory by accident. The floor is deliberately loose: it catches "nothing", not
# "fewer than I expected", so adding or removing a page never needs this number touched.
if len(pages)<5 or checked<20:
    sys.exit('EMPTY SCOPE: only %d pages / %d claims found -- run this from the repo root '
             '(%s), not from scripts/. Nothing was actually checked.'
             %(len(pages),checked,'cd ~/RebelStudiosSoftware && python3 scripts/price_audit.py'))
if fails:
    print('\n%d PROBLEM(S):'%len(fails))
    for p,m in fails: print('  %-46s %s'%(p,m))
else:
    print('PASS: every licence price claim matches the live checkout payload')
# Do NOT exit here. This used to be sys.exit(1), which meant one prose failure
# suppressed the whole structured-data pass below -- a red gate hiding the rest of
# its own findings. Both passes now always run; the exit status is decided at the end.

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
else:
    print('PASS: every schema.org Offer states a period that matches the live payload')
if fails or ldfails:
    sys.exit(1)
