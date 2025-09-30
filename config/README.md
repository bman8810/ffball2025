# Configuration Guide

## League Credentials Setup

### Sleeper API Configuration

**Step 1: Find your Sleeper user ID**

1. Go to https://sleeper.app
2. Click on your profile
3. URL will be: `https://sleeper.app/user/{user_id}`
4. Copy the `{user_id}` value

**Step 2: Configure in `config/leagues.yaml`**

```yaml
sleeper:
  user_id: "123456789"  # Your Sleeper user_id
  league_ids:           # Optional: explicit league list
    - "987654321"
    - "876543210"
```

If you don't specify `league_ids`, the system will fetch all leagues for your `user_id`.

---

### ESPN Fantasy League Configuration

**Step 1: Get ESPN cookies**

ESPN requires browser cookies for private league access:

1. Open browser, go to https://fantasy.espn.com
2. Log into your ESPN account
3. Open Developer Tools (F12)
4. Go to: Application/Storage → Cookies → espn.com
5. Find two cookies:
   - `SWID` (format: `{XXXX-XXXX-XXXX-XXXX}`)
   - `espn_s2` (long string, 200+ characters)
6. Copy both values

**Step 2: Configure in `.env` file**

```bash
ESPN_SWID="{03JFJHW-FWFWF-044G}"
ESPN_S2="AEC1qxZNZRDHSiduW%2F%2BVZenH....very_long_value"
```

**IMPORTANT**: Keep `.env` file secure! It contains your authentication credentials.

**Step 3: Add league IDs to `config/leagues.yaml`**

```yaml
espn:
  league_ids:
    - 123456  # Your ESPN league ID (numeric)
    - 654321
```

**Step 4: Verify credentials**

```bash
python3 -c "
import os
from espn_api.football import League
from dotenv import load_dotenv

load_dotenv()
league = League(
    league_id=123456,  # Your league ID
    year=2025,
    espn_s2=os.getenv('ESPN_S2'),
    swid=os.getenv('ESPN_SWID')
)
print(f'✓ League: {league.settings.name}')
print(f'✓ Teams: {len(league.teams)}')
"
```

---

## Security Best Practices

1. **Never commit `.env` or `config/leagues.yaml` to git**
   - Both files are in `.gitignore`
   - Use `.env.example` and `config/leagues.yaml.example` as templates

2. **ESPN cookies expire after ~2 years**
   - You'll need to refresh them when expired
   - System will show authentication errors when cookies are invalid

3. **Sleeper API is public**
   - No authentication required
   - user_id and league_ids are not sensitive

---

## Troubleshooting

### ESPN authentication fails

**Symptom**: "PrivateLeagueException" or "Invalid authentication"

**Fix**: Get fresh cookies from browser (see Step 1 above)

### Sleeper user has no leagues

**Symptom**: Empty array returned from user leagues endpoint

**Fix**: Verify your `user_id` is correct (check sleeper.app/user/{user_id})

### League type not supported

**Symptom**: Snapshot not created for certain leagues

**Cause**: Dynasty/keeper leagues are filtered out per specification

**Verify**: Check `league.settings.keeper_count` (should be 0 for regular leagues)

---

## Rate Limits

- **Sleeper API**: 1000 requests/minute (we use 900 for safety)
- **ESPN API**: Informal (espn-api library handles backoff)

System automatically handles rate limiting with exponential backoff.