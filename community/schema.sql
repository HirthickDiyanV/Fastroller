-- ============================================================================
-- Fastroller Layout Community — Supabase Postgres Schema + Row-Level Security
-- Paste into Supabase Dashboard -> SQL Editor -> Run
-- ============================================================================

-- 1. Public profiles (NO emails exposed publicly — only display name & avatar)
create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text not null default 'Racer' check (char_length(display_name) between 1 and 40),
  avatar_url text check (avatar_url is null or char_length(avatar_url) <= 500),
  is_moderator boolean not null default false,
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

create policy "Public can view profiles"
  on public.profiles for select
  using (true);

create policy "Users can update own display name"
  on public.profiles for update
  using (auth.uid() = id)
  with check (auth.uid() = id and is_moderator = (select p.is_moderator from public.profiles p where p.id = auth.uid()));

-- Auto-create public profile row when a user signs in with Google
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
declare
  raw_name text;
begin
  raw_name := coalesce(
    new.raw_user_meta_data ->> 'full_name',
    new.raw_user_meta_data ->> 'name',
    split_part(coalesce(new.email, 'Player'), '@', 1),
    'Player'
  );
  insert into public.profiles (id, display_name, avatar_url)
  values (
    new.id,
    left(btrim(raw_name), 40),
    left(new.raw_user_meta_data ->> 'avatar_url', 500)
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- 2. Shared layouts (data-only JSON, max 32 KB, strictly validated)
create table if not exists public.layouts (
  id uuid primary key default gen_random_uuid(),
  author_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 2 and 60),
  game_tag text not null default 'Other' check (game_tag in ('F1 25', 'Racing', 'Fighting', 'FPS', 'Trackpad', 'Slideshow', 'Other')),
  mode text not null default 'joystick' check (mode in ('joystick', 'mouse', 'absmouse', 'slide')),
  steering text not null default 'accel' check (steering in ('accel', 'gyro')),
  horizontal boolean not null default true,
  description text not null default '' check (char_length(description) <= 400),
  payload jsonb not null check (
    jsonb_typeof(payload) = 'object'
    and octet_length(payload::text) <= 32768
    and jsonb_typeof(payload -> 'items') = 'array'
    and jsonb_array_length(payload -> 'items') between 1 and 80
  ),
  downloads integer not null default 0 check (downloads >= 0),
  likes_count integer not null default 0 check (likes_count >= 0),
  is_hidden boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists layouts_game_tag_idx on public.layouts (game_tag);
create index if not exists layouts_created_at_idx on public.layouts (created_at desc);
create index if not exists layouts_likes_idx on public.layouts (likes_count desc);
create index if not exists layouts_downloads_idx on public.layouts (downloads desc);
create index if not exists layouts_author_idx on public.layouts (author_id);

alter table public.layouts enable row level security;

create policy "Anyone can read visible layouts"
  on public.layouts for select
  using (is_hidden = false or auth.uid() = author_id);

create policy "Signed-in users can upload layouts (rate limited)"
  on public.layouts for insert
  with check (
    auth.uid() = author_id
    and is_hidden = false
    and (select count(*) from public.layouts where author_id = auth.uid()) < 100
  );

create policy "Authors can update own layouts"
  on public.layouts for update
  using (auth.uid() = author_id)
  with check (auth.uid() = author_id);

create policy "Authors or moderators can delete layouts"
  on public.layouts for delete
  using (
    auth.uid() = author_id
    or exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_moderator = true)
  );

-- Keep updated_at fresh
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists layouts_updated_at on public.layouts;
create trigger layouts_updated_at
  before update on public.layouts
  for each row execute procedure public.set_updated_at();

-- 3. Likes (one like per user per layout; trigger updates likes_count)
create table if not exists public.layout_likes (
  layout_id uuid not null references public.layouts (id) on delete cascade,
  user_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (layout_id, user_id)
);

alter table public.layout_likes enable row level security;

create policy "Public can view likes"
  on public.layout_likes for select
  using (true);

create policy "Signed-in users can like"
  on public.layout_likes for insert
  with check (auth.uid() = user_id);

create policy "Users can unlike own likes"
  on public.layout_likes for delete
  using (auth.uid() = user_id);

create or replace function public.sync_layout_likes_count()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  if tg_op = 'INSERT' then
    update public.layouts set likes_count = likes_count + 1 where id = new.layout_id;
    return new;
  elsif tg_op = 'DELETE' then
    update public.layouts set likes_count = greatest(0, likes_count - 1) where id = old.layout_id;
    return old;
  end if;
  return null;
end;
$$;

drop trigger if exists layout_likes_sync on public.layout_likes;
create trigger layout_likes_sync
  after insert or delete on public.layout_likes
  for each row execute procedure public.sync_layout_likes_count();

-- 4. Moderation reports
create table if not exists public.layout_reports (
  id bigserial primary key,
  layout_id uuid not null references public.layouts (id) on delete cascade,
  reporter_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  reason text not null check (char_length(btrim(reason)) between 3 and 300),
  created_at timestamptz not null default now(),
  unique (layout_id, reporter_id)
);

alter table public.layout_reports enable row level security;

create policy "Signed-in users can report layouts"
  on public.layout_reports for insert
  with check (auth.uid() = reporter_id);

create policy "Moderators can view reports"
  on public.layout_reports for select
  using (exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_moderator = true));

-- 5. Safe download counter RPC (callable by anyone, increments by exactly 1)
create or replace function public.increment_downloads(target_layout_id uuid)
returns void
language plpgsql
security definer set search_path = public
as $$
begin
  update public.layouts
  set downloads = downloads + 1
  where id = target_layout_id and is_hidden = false;
end;
$$;

grant execute on function public.increment_downloads(uuid) to anon, authenticated;

-- 6. Convenient public read view (joins author display name without exposing auth.users)
create or replace view public.layouts_feed as
select
  l.id,
  l.author_id,
  coalesce(p.display_name, 'Player') as author_name,
  p.avatar_url as author_avatar,
  l.name,
  l.game_tag,
  l.mode,
  l.steering,
  l.horizontal,
  l.description,
  l.payload,
  l.downloads,
  l.likes_count,
  l.created_at,
  l.updated_at
from public.layouts l
left join public.profiles p on p.id = l.author_id
where l.is_hidden = false;

grant select on public.layouts_feed to anon, authenticated;

-- 7. Explicit table & sequence GRANTs (required on newer Supabase projects alongside RLS)
grant usage on schema public to anon, authenticated;
grant select on public.profiles to anon, authenticated;
grant update on public.profiles to authenticated;
grant select on public.layouts to anon, authenticated;
grant insert, update, delete on public.layouts to authenticated;
grant select on public.layout_likes to anon, authenticated;
grant insert, delete on public.layout_likes to authenticated;
grant insert on public.layout_reports to authenticated;
grant usage, select on all sequences in schema public to authenticated;
