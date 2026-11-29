"""Create a six-page, visually reviewed UI/UX and product usage guide."""
import json
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/pdf'; OUT.mkdir(parents=True,exist_ok=True)
FONT=Path('/usr/share/fonts/truetype/dejavu')
pdfmetrics.registerFont(TTFont('Atlas',str(FONT/'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('Atlas-Bold',str(FONT/'DejaVuSans-Bold.ttf')))
W,H=595.28,841.89
BLUE=colors.HexColor('#2165ef'); INK=colors.HexColor('#101f42'); MUTED=colors.HexColor('#526783')
LINE=colors.HexColor('#dce6f5'); PALE=colors.HexColor('#edf4ff')
c=canvas.Canvas(str(OUT/'egudie.pdf'),pagesize=(W,H))
c.setTitle('AI App Atlas | UI/UX & Builder Guide')
c.setAuthor('AI App Atlas')
report=json.loads((ROOT/'data/catalog/import-report.json').read_text())

def text(value,x,y,width=499,size=10,color=INK,bold=False,leading=None):
    style=ParagraphStyle('p',fontName='Atlas-Bold' if bold else 'Atlas',fontSize=size,
                         leading=leading or size*1.55,textColor=color)
    p=Paragraph(value,style); _,height=p.wrap(width,1000)
    assert y < 43 or y-height>55, f'Text overflow: {value[:70]}'
    p.drawOn(c,x,y-height)
    return y-height

def box(x,y,w,h,fill=PALE,r=12):
    c.setFillColor(fill);c.roundRect(x,y-h,w,h,r,fill=1,stroke=0)

def line(y):
    c.setStrokeColor(LINE);c.setLineWidth(.6);c.line(48,y,W-48,y)

def page(number,kicker,title,subtitle):
    c.setFillColor(colors.white);c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(BLUE);c.rect(0,H-9,W,9,fill=1,stroke=0)
    text('AI APP ATLAS',48,H-34,size=9,color=BLUE,bold=True)
    text('UI/UX &amp; BUILDER GUIDE',330,H-34,width=220,size=8,color=MUTED)
    text(kicker.upper(),48,H-89,size=8,color=BLUE,bold=True)
    end=text(title,48,H-111,size=28,bold=True,leading=34)
    text(subtitle,48,end-14,size=10,color=MUTED)
    line(49)
    text('AI App Atlas  /  November 29, 2026',48,37,size=7,color=MUTED)
    text(f'{number:02d} / 06',488,37,width=60,size=7,color=MUTED)

def image(path,x,top,width,max_height=None):
    im=Image.open(path);height=width*im.height/im.width
    if max_height and height>max_height:
        requested_width=width
        height=max_height;width=height*im.width/im.height
        x+=(requested_width-width)/2
    c.drawImage(str(path),x,top-height,width=width,height=height,mask='auto')
    return top-height

def section(title,body,y,x=48,width=499):
    y=text(title,x,y,width,size=12,bold=True)
    return text(body,x,y-7,width,size=9.5,color=MUTED)-20

page(1,'Discover / Understand / Build','Your next idea\nstarts here.'.replace('\n','<br/>'),
     'A practical guide to the interface, the decisions behind it, and your first build.')
box(40,598,515,337,PALE,16)
image(ROOT/'tmp/browser/desktop.png',49,589,497,max_height=315)
text('A familiar home for unfamiliar projects.',48,235,size=17,bold=True)
text('Browse real open-source examples. Compare a shortlist. Read the original setup guide. '
     'Keep the projects that deserve a second look.',48,202,size=10,color=MUTED)
for i,(n,label) in enumerate([(str(report['projects']),'catalog entries'),('12','color themes'),('1','personal workspace')]):
    x=48+i*172;box(x,136,155,66)
    text(n,x+14,125,width=128,size=21,color=BLUE,bold=True)
    text(label,x+14,94,width=128,size=8,color=MUTED)
c.showPage()

page(2,'The experience','One screen.<br/>Three useful spaces.',
     'A clear hierarchy keeps discovery quick and the next action easy to find.')
image(ROOT/'tmp/browser/desktop.png',48,592,499,max_height=300)
y=282
y=section('Library navigation', 'The left sidebar organizes projects into source-based categories. Counts set expectations. '
          'Saved apps, recent guides, and the personal dashboard stay together below the library.',y)
y=section('The discovery canvas', 'The center answers the main question: what should I explore? A short introduction, '
          'quick filters, and consistent project cards give every candidate a comparable shape.',y)
y=section('A helpful launchpad', 'The right rail offers a first project, a small SaaS discovery checklist, and theme choices. '
          'At smaller widths it disappears so the project list keeps its space.',y)
c.showPage()

page(3,'Everyday use','From curious<br/>to ready to build.',
     'Five small actions move you from a broad library to an informed choice.')
y=586
steps=[('Find a starting point','Browse a category, select a quick filter, or search by app name, synopsis, or technology. '
        'Press Ctrl K (Command K on Mac) to focus search. On a phone, use the search field in Discover or Explore.'),
       ('Narrow the list','In Explore, combine difficulty and stack filters. Choose a sort order and switch between card and list views. '
        'Clear filters if the results are too narrow. Filter selections live in the URL, so you can share or revisit them.'),
       ('Compare a shortlist','Tap the scale icon on a card to add it to Compare. Review up to three projects side by side, '
        'including their purpose, estimated difficulty, technology mentions, category, and cost caveats.'),
       ('Read the source guide','Open View guide for the project overview, features, technology mentions, prerequisites, '
        'setup excerpts, source files, and original README. Source links are pinned to the imported commit.'),
       ('Make it your workspace','Register or sign in to bookmark projects and mark learning progress. Find both in My dashboard. '
        'Guests can browse, compare projects, and change the theme without registering.')]
for i,(heading,body) in enumerate(steps):
    box(48,y,29,29,PALE,9);text(str(i+1),57,y-5,width=20,size=11,color=BLUE,bold=True)
    bottom=text(heading,91,y,width=456,size=12,bold=True)
    bottom=text(body,91,bottom-7,width=456,size=9.5,color=MUTED)
    y=bottom-27
box(48,115,499,52)
text('A useful first session',63,104,width=469,size=9,bold=True)
text('Explore 3 projects. Compare 2. Read 1 source guide all the way through.',63,86,width=469,size=8.5,color=MUTED)
c.showPage()

page(4,'Visual language','Calm, consistent,<br/>and a little personal.',
     'The default blue-and-white palette follows the supplied reference dashboard.')
y=583
y=section('A small set of reusable decisions','Rounded cards, fine borders, modest shadows, and Lucide icons create a consistent rhythm. '
          'One accent color identifies primary actions, active navigation, links, and selected states.',y)
y=section('Readable hierarchy','The page headline introduces the task. Section headings group choices. App titles, short synopses, '
          'difficulty estimates, and technology tags repeat in the same order. Metadata supports decisions without competing with titles.',y)
text('Twelve themes, one interface',48,y,size=12,bold=True);y-=37
palette=[('Blue','#2e7bff'),('Purple','#9554e3'),('Black','#18212f'),('White','#ffffff'),('Pink','#df53b0'),('Gold','#b58a31'),
         ('Green','#6baa53'),('Teal','#0faaa6'),('Indigo','#5e37d4'),('Rose','#d74c78'),('Amber','#e7a51b'),('Slate','#527fae')]
for i,(name,color) in enumerate(palette):
    col,row=i%6,i//6;x=48+col*85;top=y-row*70
    c.setFillColor(colors.HexColor(color));c.setStrokeColor(LINE);c.circle(x+16,top-14,14,fill=1,stroke=1)
    text(name,x,top-37,width=78,size=8.5,color=MUTED)
y-=158
y=section('Theme behavior','A theme changes CSS variables across the interface immediately. Guest selections persist in localStorage. '
          'Signed-in selections are saved to the account and restored after login. Black uses a complete dark palette; white stays neutral.',y)
y=section('Interaction without distraction','Cards lift slightly on hover. Active states use both color and an icon or label. '
          'Keyboard focus remains visible, feedback appears in status messages, and reduced-motion preferences disable transitions.',y)
c.showPage()

page(5,'Responsive & accessible','Useful on a phone.<br/>Comfortable at a desk.',
     'The same information adapts to the space available.')
image(ROOT/'tmp/browser/mobile.png',48,588,174,max_height=510)
y=588
y=section('Wide desktop','Three columns keep navigation, projects, and launchpad visible. The center uses a three-card grid.',y,248,299)
y=section('Tablet and compact desktop','The launchpad disappears below 1050 px. The grid adjusts to the space available, and top navigation moves to a second row below 850 px.',y,248,299)
y=section('Mobile','Below 650 px, the library opens from the menu button. Search appears within Discover and Explore. Below 480 px, cards use one readable column. Comparison scrolls within its own area.',y,248,299)
y=section('Accessible interaction','Semantic landmarks, labeled controls, a skip link, visible focus, descriptive action names, and reduced-motion support help keyboard and assistive-technology users.',y,248,299)
y=section('Before you customize','Keep primary actions visible. Test longer names, empty searches, large browser text, keyboard navigation, and both light and dark themes. Retest contrast after changing accent colors.',y,248,299)
c.showPage()

page(6,'Builder handoff','Run it. Explore it.<br/>Make it yours.',
     'A simple stack with a transparent source trail.')
y=585
y=section('Start with Docker','Copy .env.example to .env and set JWT_SECRET to a random value of at least 32 characters. '
          'Run <font name="Atlas-Bold">docker compose up --build</font>, then open http://localhost:8000. '
          'The named Docker volume stores SQLite outside the application image.',y)
y=section('Understand the stack','FastAPI serves a reusable HTML shell and validated JSON APIs. SQLAlchemy manages SQLite. '
          'Vanilla JavaScript handles routing and interactions. Passwords use Argon2; expiring JWTs are stored in HttpOnly cookies. '
          'Set COOKIE_SECURE=true for production HTTPS.',y)
y=section('Know what the catalog contains',f'The snapshot contains {report["projects"]} entries, including course examples and nested tutorial projects. '
          f'All {report["readmes_found"]} upstream README files were retrieved. {len(report["missing_readme_projects"])} entries have missing or empty README content and are flagged. '
          'Coverage details live in data/catalog/import-report.json. Difficulty and SaaS prompts are editorial; setup blocks are source excerpts.',y)
y=section('Refresh and deploy','Run scripts/import_catalog.py with the project Python environment and network access, then restart the server. '
          'For Render, use the Docker runtime, supply JWT_SECRET, enable secure cookies, and attach a persistent disk at /var/data. '
          'Do not use ephemeral SQLite storage for accounts you want to keep.',y)
y=section('References and next edits','The supplied dashboard image is the primary visual reference. Byte-Sized Algorithms provides additional UI inspiration. '
          'The source catalog comes from shubhamsaboo/awesome-llm-apps. The local Readme.md documents startup, APIs, refresh, and validation.',y)
line(y+5)
y=text('SOURCE LINKS',48,y-8,size=8,color=BLUE,bold=True)-14
for label,url in [('UI inspiration','https://byte-sized-algorithms.vercel.app/'),('Project source','https://github.com/shubhamsaboo/awesome-llm-apps')]:
    y=text(f'<link href="{url}" color="#2165ef">{label}: {escape(url)}</link>',48,y,size=7.5,color=MUTED)-5
c.showPage();c.save()
print(OUT/'egudie.pdf')
