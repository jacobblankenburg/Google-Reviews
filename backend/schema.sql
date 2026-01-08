-- Review Pulse Database Schema for Supabase
-- Run this in the Supabase SQL Editor

-- Users table (extends Supabase auth.users)
CREATE TABLE public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    google_access_token TEXT,
    google_refresh_token TEXT,
    token_expires_at TIMESTAMPTZ,
    plan TEXT DEFAULT 'free' CHECK (plan IN ('free', 'starter', 'pro', 'enterprise')),
    reviews_this_month INT DEFAULT 0,
    billing_cycle_start DATE,
    stripe_customer_id TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Enable Row Level Security
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

-- Users can only read their own data
CREATE POLICY "Users can view own data" ON public.users
    FOR SELECT USING (auth.uid() = id);

-- Users can update their own data
CREATE POLICY "Users can update own data" ON public.users
    FOR UPDATE USING (auth.uid() = id);

-- Business locations connected by user
CREATE TABLE public.locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES public.users(id) ON DELETE CASCADE NOT NULL,
    google_location_id TEXT NOT NULL,
    name TEXT NOT NULL,
    address TEXT,
    phone TEXT,
    category TEXT,
    tone TEXT DEFAULT 'professional' CHECK (tone IN ('professional', 'friendly', 'casual', 'apologetic')),
    custom_instructions TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, google_location_id)
);

-- Enable Row Level Security
ALTER TABLE public.locations ENABLE ROW LEVEL SECURITY;

-- Users can only access their own locations
CREATE POLICY "Users can view own locations" ON public.locations
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own locations" ON public.locations
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own locations" ON public.locations
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own locations" ON public.locations
    FOR DELETE USING (auth.uid() = user_id);

-- Reviews fetched from Google
CREATE TABLE public.reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    location_id UUID REFERENCES public.locations(id) ON DELETE CASCADE NOT NULL,
    google_review_id TEXT NOT NULL,
    reviewer_name TEXT,
    star_rating INT CHECK (star_rating BETWEEN 1 AND 5),
    review_text TEXT,
    review_time TIMESTAMPTZ,
    ai_response TEXT,
    response_status TEXT DEFAULT 'pending' CHECK (response_status IN ('pending', 'approved', 'edited', 'posted', 'skipped')),
    posted_response TEXT,
    posted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(location_id, google_review_id)
);

-- Enable Row Level Security
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;

-- Users can only access reviews for their locations
CREATE POLICY "Users can view own reviews" ON public.reviews
    FOR SELECT USING (
        location_id IN (
            SELECT id FROM public.locations WHERE user_id = auth.uid()
        )
    );

CREATE POLICY "Users can insert own reviews" ON public.reviews
    FOR INSERT WITH CHECK (
        location_id IN (
            SELECT id FROM public.locations WHERE user_id = auth.uid()
        )
    );

CREATE POLICY "Users can update own reviews" ON public.reviews
    FOR UPDATE USING (
        location_id IN (
            SELECT id FROM public.locations WHERE user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete own reviews" ON public.reviews
    FOR DELETE USING (
        location_id IN (
            SELECT id FROM public.locations WHERE user_id = auth.uid()
        )
    );

-- Indexes for performance
CREATE INDEX idx_reviews_location ON public.reviews(location_id);
CREATE INDEX idx_reviews_status ON public.reviews(response_status);
CREATE INDEX idx_reviews_time ON public.reviews(review_time DESC);
CREATE INDEX idx_locations_user ON public.locations(user_id);
CREATE INDEX idx_users_token_expiry ON public.users(token_expires_at);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update updated_at for users
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Trigger to auto-update updated_at for reviews
CREATE TRIGGER update_reviews_updated_at
    BEFORE UPDATE ON public.reviews
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Grant access to authenticated users
GRANT USAGE ON SCHEMA public TO authenticated;
GRANT ALL ON public.users TO authenticated;
GRANT ALL ON public.locations TO authenticated;
GRANT ALL ON public.reviews TO authenticated;
