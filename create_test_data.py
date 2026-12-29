"""Replaces one user's competitors with invented companies that show every feature.

Each gets half a year of prices, changes, a finished report, and pictures of its
pricing page before and after the latest price change. No keys are needed.

This first deletes every competitor and report of the account, so it lists them
and asks before changing anything. Run it from the project root:

    uv run python create_test_data.py you@example.com
"""

import argparse
import asyncio
import io
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw
from sqlalchemy import delete, select

from src.config import settings
from src.database import async_session_maker
from src.core.pdf.generator import PDFReportGenerator
from src.domains.competitors.models import Competitor
from src.domains.prices.models import PriceReading
from src.domains.reports.models import Report, REPORT_STATUS_COMPLETED
from src.domains.snapshots import pictures
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.pages import CapturedPage, store_pages
from src.domains.users.models import User

NOW = datetime.now(timezone.utc)

# prices: days ago -> price per month of each plan, oldest first
# changes: days ago, category, impact, summary
DEMO_COMPANIES = [
    {
        'name': 'Brightboard', 'own': True, 'industry': 'Productivity', 'country': 'India',
        'description': 'Your own company in this demo.', 'tagline': 'Simple boards for small teams',
        'prices': {170: {'Starter': 0, 'Team': 11, 'Business': 24}, 20: {'Starter': 0, 'Team': 12, 'Business': 24}},
        'features': ['Free plan for five people', 'Works offline', 'Made for small teams'],
        'customers': ['Small businesses', 'Students'], 'jobs': 3, 'departments': ['Engineering'], 'trend': 'stable',
        'changes': [],
    },
    {
        'name': 'Orbitdesk', 'industry': 'Productivity', 'country': 'United States',
        'description': 'A shared workspace for project planning.', 'tagline': 'Plan every project in one place',
        'prices': {
            175: {'Free': 0, 'Team': 15, 'Business': 32}, 110: {'Free': 0, 'Team': 17, 'Business': 32},
            48: {'Free': 0, 'Team': 17, 'Business': 36}, 4: {'Free': 0, 'Team': 21, 'Business': 36},
        },
        'features': ['Timeline and calendar views', 'AI meeting notes', '200 integrations'],
        'customers': ['Startups', 'Agencies'], 'jobs': 18, 'departments': ['Sales', 'Engineering'], 'trend': 'hiring',
        'changes': [
            (4, 'Pricing', 'High', 'Raised the Team plan from $17 to $21 per month.'),
            (12, 'Hiring', 'Medium', 'Opened six sales jobs in London.'),
            (31, 'Features', 'Medium', 'Added AI notes for recorded meetings.'),
        ],
    },
    {
        'name': 'Finchflow', 'industry': 'Automation', 'country': 'Canada',
        'description': 'No-code workflows for support teams.', 'tagline': 'Automate support without code',
        'prices': {
            168: {'Basic': 19, 'Growth': 49, 'Scale': 120}, 75: {'Basic': 19, 'Growth': 45, 'Scale': 120},
            9: {'Basic': 14, 'Growth': 45, 'Scale': 120},
        },
        'features': ['Automatic ticket routing', 'Drag and drop builder', 'WhatsApp channel'],
        'customers': ['Support teams', 'Online shops'], 'jobs': 7, 'departments': ['Support'], 'trend': 'stable',
        'changes': [
            (9, 'Pricing', 'High', 'Cut the Basic plan from $19 to $14 per month.'),
            (26, 'Marketing', 'Low', 'Published three customer stories.'),
        ],
    },
    {
        'name': 'Relaynest', 'industry': 'Automation', 'country': 'Germany',
        'description': 'Connects sales tools and automates handoffs.', 'tagline': 'From lead to deal, automatically',
        'prices': {160: {'Pro': 29, 'Company': 79}, 15: {'Free': 0, 'Pro': 29, 'Company': 89}},
        'features': ['CRM sync', 'Lead scoring', 'Hosted in the EU'],
        'customers': ['Sales teams', 'Larger companies'], 'jobs': 11, 'departments': ['Engineering', 'Marketing'],
        'trend': 'hiring',
        'changes': [
            (15, 'Pricing', 'High', 'Added a free plan for up to three users and raised Company to $89.'),
            (40, 'Homepage', 'Medium', 'The homepage now speaks to larger companies.'),
        ],
    },
]


def tiers_of(company: dict, prices: dict[str, int]) -> list[dict]:
    """The plans as the AI would have read them from the page."""
    return [
        {
            'tier_name': name, 'price': f'${amount}/mo' if amount else 'Free', 'billing_cycle': 'monthly',
            'key_features': company['features'][: index + 1],
        }
        for index, (name, amount) in enumerate(prices.items())
    ]


def draw_pricing_page(company: dict, prices: dict[str, int]) -> bytes:
    """Draws a simple pricing page, as a stand-in for a picture of a real one."""
    page = Image.new('RGB', (1200, 1500), '#f7f7f5')
    draw = ImageDraw.Draw(page)
    draw.rectangle((0, 0, 1200, 110), fill='#23304d')
    draw.text((60, 32), company['name'], fill='white', font_size=42)
    draw.text((60, 190), company['tagline'], fill='#23304d', font_size=54)
    draw.text((60, 270), 'Choose a plan. Change it whenever you like.', fill='#5b6170', font_size=28)
    width = (1080 - 30 * (len(prices) - 1)) // len(prices)
    for index, (name, amount) in enumerate(prices.items()):
        left = 60 + index * (width + 30)
        draw.rounded_rectangle((left, 370, left + width, 880), radius=28, fill='white', outline='#d9dbe0', width=2)
        draw.text((left + 36, 410), name, fill='#23304d', font_size=34)
        draw.text((left + 36, 475), f'${amount}', fill='#23304d', font_size=84)
        draw.text((left + 36, 580), 'per month', fill='#5b6170', font_size=26)
        for row, feature in enumerate(company['features'][: index + 1]):
            draw.text((left + 36, 670 + row * 46), feature, fill='#5b6170', font_size=22)
    draw.text((60, 990), 'Questions and answers', fill='#23304d', font_size=40)
    for row, line in enumerate(('Can I cancel at any time? Yes.', 'Do you offer discounts for schools? Ask us.', 'Where is my data stored? In the region you choose.')):
        draw.text((60, 1070 + row * 60), line, fill='#5b6170', font_size=28)
    file = io.BytesIO()
    page.save(file, 'PNG')
    return file.getvalue()


async def add_company(db, user_id: str, company: dict) -> None:
    """Saves one company with its prices, changes, pictures and report."""
    website = f"https://{company['name'].lower()}.example"
    competitor = Competitor(
        id=str(uuid.uuid4()), user_id=user_id, company_name=company['name'], website=website,
        industry=company['industry'], country=company['country'], description=company['description'],
        is_own_company=company.get('own', False), created_at=NOW - timedelta(days=180),
        # The addresses are invented, so nothing should try to check them.
        is_active=False,
    )
    db.add(competitor)
    await db.flush()

    previous = None
    for number, (days, prices) in enumerate(company['prices'].items()):
        at = NOW - timedelta(days=days)
        text = '\n'.join([company['tagline'], *(f'{name}: ${amount} per month' for name, amount in prices.items())])
        snapshot = CompetitorSnapshot(
            id=str(uuid.uuid4()), competitor_id=competitor.id, source_url=website,
            content_hash=uuid.uuid4().hex * 2, created_at=at,
        )
        name = f'{snapshot.id}-0.webp'
        pictures.store_picture(draw_pricing_page(company, prices), competitor.id, name)
        areas = None
        if previous:
            areas = pictures.find_changed_areas(
                pictures.picture_path(competitor.id, previous), pictures.picture_path(competitor.id, name)
            )
        store_pages(snapshot, [CapturedPage(f'{website}/pricing', 'Pricing', 'pricing', text, name, areas)])
        previous = name
        db.add(snapshot)
        await db.flush()
        db.add(PriceReading(
            competitor_id=competitor.id, snapshot_id=snapshot.id, source_url=f'{website}/pricing',
            tiers=tiers_of(company, prices), captured_at=at,
        ))
        for days_ago, category, impact, summary in company['changes']:
            if days_ago == days:
                db.add(ChangeEvent(
                    competitor_id=competitor.id, snapshot_id=snapshot.id, category=category,
                    impact_score=impact, summary=summary, created_at=at,
                ))
    for days_ago, category, impact, summary in company['changes']:
        if days_ago not in company['prices']:
            db.add(ChangeEvent(
                competitor_id=competitor.id, category=category, impact_score=impact, summary=summary,
                created_at=NOW - timedelta(days=days_ago),
            ))

    latest = tiers_of(company, list(company['prices'].values())[-1])
    findings = {
        'research': {
            'tagline': company['tagline'], 'key_differentiators': company['features'],
            'target_customers': company['customers'], 'primary_use_cases': [], 'tech_stack_signals': [],
        },
        'pricing': {'tiers': latest, 'pricing_model': 'subscription'},
        'hiring': {
            'postings': [], 'total_open_roles': company['jobs'], 'top_departments': company['departments'],
            'growth_signal': company['trend'],
        },
    }
    report = Report(
        id=str(uuid.uuid4()), competitor_id=competitor.id, status=REPORT_STATUS_COMPLETED,
        summary=f"{company['name']}: {company['description']} It has {company['jobs']} open jobs.",
        strengths=', '.join(company['features']), weaknesses='Few details about security on the website',
        opportunities='Offer a simpler plan to its smallest customers', threats='It may add your best feature next',
        pricing_analysis='Monthly plans per team. See the price history for every change.',
        feature_analysis=', '.join(company['features']), market_position=company['tagline'],
        raw_ai_response=json.dumps(findings), created_at=NOW - timedelta(days=2),
    )
    db.add(report)
    await db.flush()
    try:
        report.pdf_path = PDFReportGenerator().generate_pdf(report=report)
    except Exception as e:
        print(f"PDF generation failed for {company['name']}: {e}")


def confirm_deletion(email: str, competitors: list[Competitor]) -> bool:
    """Shows what would be lost and waits for the word "delete"."""
    if not competitors:
        return True
    print(f'This permanently deletes {len(competitors)} competitor(s) of {email}, with all their reports:')
    for comp in competitors:
        print(f'  - {comp.company_name}')
    return input('Type "delete" to continue: ').strip().lower() == 'delete'


async def create_test_data(email: str):
    if not settings.is_development:
        sys.exit(f'Refusing to run: ENV is "{settings.env}", and this script is for development only.')

    async with async_session_maker() as db:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user:
            sys.exit(f'No account uses {email}. Sign up in the app first.')
        target_user_id = user.id

        existing = await db.execute(select(Competitor).where(Competitor.user_id == target_user_id))
        competitors = list(existing.scalars().all())
        if not confirm_deletion(email, competitors):
            sys.exit('Nothing was changed.')

        for comp in competitors:
            print(f'Deleting existing: {comp.company_name}')
            await db.execute(delete(Report).where(Report.competitor_id == comp.id))
            await db.delete(comp)
            pictures.delete_pictures(comp.id)
        await db.flush()

        for company in DEMO_COMPANIES:
            await add_company(db, target_user_id, company)
            print(f"Created {company['name']}")

        await db.commit()
        print('All demo companies are ready. They are paused, because their websites are invented.')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Replace one account\'s competitors with demo companies.')
    parser.add_argument('email', help='email address of the account to fill')
    asyncio.run(create_test_data(parser.parse_args().email))
