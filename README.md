# Review Pulse

**AI-Powered Review Response SaaS**

Never miss a review again. Automatically generate personalized responses to Google Business Profile reviews with AI, delivered for one-click approval.

## Overview

Review Pulse helps local businesses respond to Google reviews efficiently by:
- Automatically fetching new reviews every 15 minutes
- Generating personalized AI responses using GPT-4o
- Sending email notifications with one-click approval
- Posting approved responses directly to Google

## Tech Stack

### Backend
- **FastAPI** - Modern, fast Python web framework
- **Supabase** - PostgreSQL database with auth and real-time features
- **OpenAI GPT-4o** - AI-powered review response generation
- **Google Business Profile API** - Fetch and respond to reviews
- **Resend** - Email notifications
- **Stripe** - Subscription billing
- **APScheduler** - Background job scheduling

### Frontend (Coming Soon)
- **Next.js 14** - React framework with App Router
- **Tailwind CSS** - Utility-first CSS
- **shadcn/ui** - Component library

## Project Structure

```
review-pulse/
├── backend/
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py               # Environment configuration
│   ├── database.py             # Supabase client and database operations
│   ├── schema.sql              # Database schema
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example            # Environment variables template
│   ├── routers/
│   │   ├── auth.py             # Google OAuth authentication
│   │   ├── locations.py        # Business location management
│   │   ├── reviews.py          # Review management and AI responses
│   │   └── webhooks.py         # Stripe webhooks
│   ├── services/
│   │   ├── ai.py               # OpenAI GPT-4o integration
│   │   ├── google.py           # Google Business Profile API client
│   │   └── email.py            # Email notification service
│   └── jobs/
│       └── scheduler.py        # Background jobs (review sync, token refresh)
└── README.md
```

## Quick Start

### Prerequisites

- Python 3.11+
- Supabase account
- OpenAI API key
- Google Cloud Console project (for OAuth and Business Profile API)
- Resend account (for emails)
- Stripe account (for payments)

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/review-pulse.git
cd review-pulse
```

### 2. Set Up Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
```

### 3. Configure Environment Variables

Edit `backend/.env` with your credentials:

```env
# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-role-key

# Google OAuth
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback

# OpenAI
OPENAI_API_KEY=sk-proj-your-api-key

# Resend
RESEND_API_KEY=re_your-api-key
FROM_EMAIL=reviews@yourdomain.com

# Stripe
STRIPE_SECRET_KEY=sk_test_your-secret-key
STRIPE_WEBHOOK_SECRET=whsec_your-webhook-secret
STRIPE_PRICE_STARTER=price_starter_id
STRIPE_PRICE_PRO=price_pro_id
```

### 4. Set Up Supabase Database

1. Create a new Supabase project
2. Go to the SQL Editor
3. Run the SQL from `backend/schema.sql`
4. This creates:
   - `users` table
   - `locations` table
   - `reviews` table
   - Row Level Security policies
   - Indexes for performance

### 5. Set Up Google Cloud Console

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable APIs:
   - Google Business Profile API
   - Google My Business API
4. Create OAuth 2.0 credentials:
   - Application type: Web application
   - Authorized redirect URIs: `http://localhost:8000/auth/google/callback`
5. Copy Client ID and Client Secret to `.env`

### 6. Get OpenAI API Key

1. Go to [OpenAI Platform](https://platform.openai.com)
2. Create an API key
3. Add to `.env` as `OPENAI_API_KEY`

### 7. Set Up Resend

1. Create account at [Resend](https://resend.com)
2. Get API key
3. Verify your domain for sending emails
4. Add API key to `.env`

### 8. Set Up Stripe

1. Create account at [Stripe](https://stripe.com)
2. Get test API keys
3. Create products and prices for your plans:
   - Starter: $49/month
   - Pro: $99/month
   - Enterprise: $149/month
4. Set up webhook endpoint: `https://your-domain.com/webhooks/stripe`
5. Add webhook secret and price IDs to `.env`

### 9. Run the Backend

```bash
cd backend
python main.py
```

The API will be available at `http://localhost:8000`

Visit `http://localhost:8000/docs` for interactive API documentation.

## API Endpoints

### Authentication

- `GET /auth/google/login` - Initiate Google OAuth
- `GET /auth/google/callback` - OAuth callback
- `POST /auth/refresh` - Refresh access token
- `POST /auth/logout` - Logout user
- `GET /auth/me` - Get current user

### Locations

- `GET /locations` - List user's business locations
- `GET /locations/{id}` - Get specific location
- `POST /locations/sync` - Sync locations from Google
- `PUT /locations/{id}` - Update location settings (tone, custom instructions)

### Reviews

- `GET /reviews` - List reviews with filters
- `GET /reviews/{id}` - Get specific review
- `POST /reviews/sync` - Sync reviews from Google and generate AI responses
- `POST /reviews/{id}/approve` - Approve and post response to Google
- `POST /reviews/{id}/edit` - Edit AI response
- `POST /reviews/{id}/skip` - Skip review (no response needed)
- `POST /reviews/{id}/regenerate` - Regenerate AI response

### Webhooks

- `POST /webhooks/stripe` - Stripe webhook handler
- `POST /webhooks/stripe/create-checkout-session` - Create checkout session
- `POST /webhooks/stripe/create-portal-session` - Create customer portal

## Background Jobs

The application runs three background jobs:

1. **Review Sync** (Every 15 minutes)
   - Fetches new reviews from Google for all active users
   - Generates AI responses
   - Sends email notifications

2. **Token Refresh** (Every 30 minutes)
   - Refreshes Google OAuth tokens expiring soon
   - Prevents authentication failures

3. **Monthly Counter Reset** (Daily at midnight)
   - Resets review counters for billing cycles
   - Manages plan limits

## Subscription Plans

| Plan | Price | Reviews/Month | Features |
|------|-------|---------------|----------|
| Free | $0 | 5 | Basic features, single location |
| Starter | $49 | 20 | Email notifications, custom tone |
| Pro | $99 | Unlimited | All features, priority support |
| Enterprise | $149 | Unlimited | Multi-location, custom instructions |

## AI Response Generation

The system uses OpenAI GPT-4o to generate personalized responses following these guidelines:

- Thank reviewer by name
- Match business tone (professional, friendly, casual, apologetic)
- For 4-5 stars: Express gratitude, highlight specifics
- For 3 stars: Acknowledge diplomatically, offer to improve
- For 1-2 stars: Apologize sincerely, offer to make it right
- Keep responses 2-4 sentences (50-100 words)
- Sound human, not corporate

## Deployment

### Backend Deployment (Railway/Render)

1. Push code to GitHub
2. Connect Railway/Render to your repository
3. Set environment variables
4. Deploy

### Frontend Deployment (Vercel)

Coming soon

## Development

### Running Tests

```bash
cd backend
pytest
```

### Code Style

```bash
# Format code
black .

# Lint code
flake8 .
```

## Security

- Google OAuth tokens encrypted in database
- Row Level Security (RLS) enabled on all tables
- Stripe webhook signature verification
- Environment variables for sensitive data
- HTTPS required in production

## Cost Estimates

Monthly costs at 100 users:

- Supabase: $25
- OpenAI: ~$50 (2000 reviews)
- Vercel: $20
- Railway: $20
- Resend: $20
- **Total: ~$135/month**

**Break-even: 2-3 paying customers**

## Troubleshooting

### Google OAuth Not Working

- Verify redirect URI matches exactly
- Check that APIs are enabled in Google Cloud Console
- Ensure OAuth consent screen is configured

### Reviews Not Syncing

- Check Google OAuth token is valid
- Verify user has Google Business Profile
- Check background job scheduler is running

### Email Notifications Not Sending

- Verify Resend API key
- Check domain is verified
- Review Resend logs

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License

## Support

For issues or questions:
- GitHub Issues: [Create an issue](https://github.com/yourusername/review-pulse/issues)
- Email: support@reviewpulse.app

## Roadmap

- [ ] Frontend dashboard (Next.js)
- [ ] Mobile app (React Native)
- [ ] Multi-language support
- [ ] Yelp integration
- [ ] Facebook reviews integration
- [ ] Analytics dashboard
- [ ] Team collaboration features
- [ ] Custom AI training per business

## Credits

Built with:
- [FastAPI](https://fastapi.tiangolo.com/)
- [Supabase](https://supabase.com/)
- [OpenAI](https://openai.com/)
- [Stripe](https://stripe.com/)
- [Resend](https://resend.com/)

---

Made with ❤️ for local businesses
