"""Replaces one user's competitors with demo companies, each with a finished report.

This first deletes every competitor and report of the account, so it lists them
and asks before changing anything. Run it from the project root:

    uv run python create_test_data.py you@example.com
"""

import argparse
import asyncio
import sys
import uuid
from datetime import datetime, timedelta
from src.config import settings
from src.database import async_session_maker
from src.domains.reports.models import Report, REPORT_STATUS_COMPLETED
from src.domains.competitors.models import Competitor
from src.domains.users.models import User
from src.core.pdf.generator import PDFReportGenerator
from sqlalchemy import select, delete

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
        await db.flush()

        test_companies = [
            {
                'name': 'OpenAI',
                'website': 'https://openai.com',
                'description': 'AI research and deployment company, creator of ChatGPT and DALL-E',
                'industry': 'Artificial Intelligence',
                'country': 'United States',
            },
            {
                'name': 'Anthropic',
                'website': 'https://anthropic.com',
                'description': 'AI safety company, creator of Claude AI assistant',
                'industry': 'Artificial Intelligence',
                'country': 'United States',
            },
            {
                'name': 'Google DeepMind',
                'website': 'https://deepmind.google',
                'description': 'AI research subsidiary of Alphabet, creator of Gemini',
                'industry': 'Artificial Intelligence',
                'country': 'United Kingdom',
            },
            {
                'name': 'Perplexity AI',
                'website': 'https://perplexity.ai',
                'description': 'AI-powered answer engine, competitor to Google Search',
                'industry': 'Artificial Intelligence',
                'country': 'United States',
            },
        ]

        generator = PDFReportGenerator()
        for company in test_companies:
            comp_id = str(uuid.uuid4())
            competitor = Competitor(
                id=comp_id,
                user_id=target_user_id,
                company_name=company['name'],
                website=company['website'],
                industry=company['industry'],
                country=company['country'],
                description=company['description'],
                is_active=True,
                created_at=datetime.utcnow() - timedelta(days=30),
            )
            db.add(competitor)
            await db.flush()

            report_id = str(uuid.uuid4())
            report = Report(
                id=report_id,
                competitor_id=comp_id,
                status=REPORT_STATUS_COMPLETED,
                summary=f"{company['name']} is a leading AI company with strong market position. They have innovative products and growing user base, but face intense competition from larger tech giants.",
                strengths='Strong brand recognition, cutting-edge AI research, large user base, venture funding',
                weaknesses='Limited monetization compared to competitors, slower enterprise adoption, ethical concerns',
                opportunities='Enterprise AI market expansion, international growth, API ecosystem',
                threats='Big tech competition (Google, Microsoft), regulatory scrutiny, open-source alternatives',
                pricing_analysis='Freemium model with premium tiers. OpenAI: $20/mo for ChatGPT Plus. Anthropic: tiered API pricing. Perplexity: free + Pro $20/mo.',
                feature_analysis='Core AI capabilities, chat interfaces, API access. Differentiation in model quality and safety features.',
                market_position='Leading AI company with strong developer adoption. Facing competition from established tech giants.',
                raw_ai_response='mock data for testing',
                email_status='pending',
                created_at=datetime.utcnow() - timedelta(days=5),
            )
            db.add(report)
            await db.flush()

            try:
                pdf_path = generator.generate_pdf(report=report)
                report.pdf_path = pdf_path
                print(f"Created {company['name']} with report {report_id[:8]}...")
            except Exception as e:
                print(f"PDF generation failed for {company['name']}: {e}")

        await db.commit()
        print('All test companies created successfully!')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Replace one account\'s competitors with demo companies.')
    parser.add_argument('email', help='email address of the account to fill')
    asyncio.run(create_test_data(parser.parse_args().email))
