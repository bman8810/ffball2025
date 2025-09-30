/**
 * Leagues Management Page
 *
 * Manage fantasy league configurations.
 * Features:
 * - List all configured leagues
 * - Add new league (Sleeper or ESPN)
 * - Remove league configuration
 * - Form validation
 */

'use client';

import { useState, useEffect } from 'react';
import {
  getLeagues,
  addLeague,
  deleteLeague,
  getErrorMessage,
  type LeagueConfig,
  type LeagueConfigCreate,
} from '../../services/api-client';

export default function LeaguesPage() {
  const [leagues, setLeagues] = useState<LeagueConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showAddForm, setShowAddForm] = useState(false);

  // Fetch leagues
  const fetchLeagues = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getLeagues({ activeOnly: false });
      setLeagues(response.leagues);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLeagues();
  }, []);

  // Handle delete league
  const handleDelete = async (leagueId: string) => {
    if (!confirm('Are you sure you want to remove this league?')) {
      return;
    }

    try {
      await deleteLeague(leagueId);
      await fetchLeagues(); // Refresh list
    } catch (err) {
      alert(`Failed to delete league: ${getErrorMessage(err)}`);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">My Leagues</h1>
              <p className="text-sm text-gray-600">Manage your fantasy football league connections</p>
            </div>
            <nav className="flex gap-4">
              <a href="/dashboard" className="text-gray-600 hover:text-gray-900">Dashboard</a>
              <a href="/leagues" className="text-blue-600 font-medium">Leagues</a>
              <a href="/settings" className="text-gray-600 hover:text-gray-900">Settings</a>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-4xl mx-auto px-4 py-8">
        {/* Add League Button */}
        <div className="mb-6 flex justify-between items-center">
          <h2 className="text-xl font-semibold">Connected Leagues</h2>
          <button
            onClick={() => setShowAddForm(!showAddForm)}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 font-medium"
          >
            {showAddForm ? 'Cancel' : '+ Add League'}
          </button>
        </div>

        {/* Add League Form */}
        {showAddForm && (
          <AddLeagueForm
            onSuccess={() => {
              setShowAddForm(false);
              fetchLeagues();
            }}
            onCancel={() => setShowAddForm(false)}
          />
        )}

        {/* Loading State */}
        {loading && (
          <div className="flex justify-center py-12">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="border border-red-300 rounded-lg p-6 bg-red-50 text-red-700 mb-6">
            <p className="font-semibold">Error loading leagues</p>
            <p className="text-sm">{error}</p>
          </div>
        )}

        {/* Leagues List */}
        {!loading && !error && (
          <div className="space-y-4">
            {leagues.length === 0 ? (
              <div className="border border-gray-300 rounded-lg p-12 bg-white text-center text-gray-500">
                <div className="text-4xl mb-4">🏈</div>
                <h3 className="font-semibold mb-2">No Leagues Connected</h3>
                <p className="text-sm mb-4">Add your first league to start getting recommendations.</p>
                <button
                  onClick={() => setShowAddForm(true)}
                  className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 font-medium"
                >
                  Add Your First League
                </button>
              </div>
            ) : (
              leagues.map((league) => (
                <LeagueCard
                  key={league.id}
                  league={league}
                  onDelete={handleDelete}
                />
              ))
            )}
          </div>
        )}
      </main>
    </div>
  );
}

// ============================================================================
// League Card Component
// ============================================================================

function LeagueCard({
  league,
  onDelete,
}: {
  league: LeagueConfig;
  onDelete: (id: string) => void;
}) {
  return (
    <div className="border rounded-lg p-6 bg-white shadow-sm">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <div className="flex items-center gap-3 mb-2">
            <h3 className="text-lg font-semibold">
              {league.league_name || `League ${league.league_id}`}
            </h3>
            <span
              className={`px-2 py-1 text-xs font-medium rounded ${
                league.platform === 'sleeper'
                  ? 'bg-blue-100 text-blue-700'
                  : 'bg-red-100 text-red-700'
              }`}
            >
              {league.platform.toUpperCase()}
            </span>
            {!league.active && (
              <span className="px-2 py-1 text-xs font-medium rounded bg-gray-100 text-gray-600">
                INACTIVE
              </span>
            )}
          </div>

          <div className="text-sm text-gray-600 space-y-1">
            <div>
              <span className="font-medium">League ID:</span> {league.league_id}
            </div>
            <div>
              <span className="font-medium">Added:</span>{' '}
              {new Date(league.created_at).toLocaleDateString()}
            </div>
            {league.notification_enabled && (
              <div className="text-green-600">
                <span className="font-medium">✓ Notifications enabled</span>
              </div>
            )}
          </div>
        </div>

        <div className="flex gap-2">
          <button
            onClick={() => onDelete(league.id)}
            className="px-3 py-1.5 text-sm text-red-600 border border-red-300 rounded hover:bg-red-50 font-medium"
          >
            Remove
          </button>
        </div>
      </div>
    </div>
  );
}

// ============================================================================
// Add League Form Component
// ============================================================================

function AddLeagueForm({
  onSuccess,
  onCancel,
}: {
  onSuccess: () => void;
  onCancel: () => void;
}) {
  const [platform, setPlatform] = useState<'sleeper' | 'espn'>('sleeper');
  const [leagueId, setLeagueId] = useState('');
  const [sleeperUserId, setSleeperUserId] = useState('');
  const [espnSwid, setEspnSwid] = useState('');
  const [espnS2, setEspnS2] = useState('');
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const config: LeagueConfigCreate = {
        platform,
        league_id: leagueId,
        credentials:
          platform === 'sleeper'
            ? { user_id: sleeperUserId }
            : { swid: espnSwid, espn_s2: espnS2 },
        notification_enabled: notificationsEnabled,
      };

      await addLeague(config);
      onSuccess();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="border rounded-lg p-6 bg-white shadow-sm mb-6">
      <h3 className="text-lg font-semibold mb-4">Add New League</h3>

      <form onSubmit={handleSubmit}>
        {/* Platform Selection */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Platform
          </label>
          <div className="flex gap-4">
            <button
              type="button"
              onClick={() => setPlatform('sleeper')}
              className={`flex-1 py-3 px-4 rounded-lg border-2 font-medium transition-colors ${
                platform === 'sleeper'
                  ? 'border-blue-600 bg-blue-50 text-blue-700'
                  : 'border-gray-300 bg-white text-gray-700 hover:border-gray-400'
              }`}
            >
              Sleeper
            </button>
            <button
              type="button"
              onClick={() => setPlatform('espn')}
              className={`flex-1 py-3 px-4 rounded-lg border-2 font-medium transition-colors ${
                platform === 'espn'
                  ? 'border-red-600 bg-red-50 text-red-700'
                  : 'border-gray-300 bg-white text-gray-700 hover:border-gray-400'
              }`}
            >
              ESPN
            </button>
          </div>
        </div>

        {/* League ID */}
        <div className="mb-4">
          <label htmlFor="league-id" className="block text-sm font-medium text-gray-700 mb-2">
            League ID
          </label>
          <input
            id="league-id"
            type="text"
            value={leagueId}
            onChange={(e) => setLeagueId(e.target.value)}
            placeholder={platform === 'sleeper' ? 'e.g., 123456789' : 'e.g., 12345'}
            required
            className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* Sleeper Credentials */}
        {platform === 'sleeper' && (
          <div className="mb-4">
            <label htmlFor="sleeper-user-id" className="block text-sm font-medium text-gray-700 mb-2">
              Sleeper User ID
            </label>
            <input
              id="sleeper-user-id"
              type="text"
              value={sleeperUserId}
              onChange={(e) => setSleeperUserId(e.target.value)}
              placeholder="Your Sleeper user ID"
              required
              className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <p className="text-xs text-gray-500 mt-1">
              Find your user ID in Sleeper app settings
            </p>
          </div>
        )}

        {/* ESPN Credentials */}
        {platform === 'espn' && (
          <>
            <div className="mb-4">
              <label htmlFor="espn-swid" className="block text-sm font-medium text-gray-700 mb-2">
                SWID Cookie
              </label>
              <input
                id="espn-swid"
                type="text"
                value={espnSwid}
                onChange={(e) => setEspnSwid(e.target.value)}
                placeholder="{ABC-123-DEF-456}"
                required
                className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div className="mb-4">
              <label htmlFor="espn-s2" className="block text-sm font-medium text-gray-700 mb-2">
                ESPN_S2 Cookie
              </label>
              <textarea
                id="espn-s2"
                value={espnS2}
                onChange={(e) => setEspnS2(e.target.value)}
                placeholder="Long ESPN_S2 token..."
                required
                rows={3}
                className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-xs text-gray-500 mt-1">
                Find these cookies in your browser's developer tools when logged into ESPN
              </p>
            </div>
          </>
        )}

        {/* Notifications */}
        <div className="mb-6">
          <label className="flex items-center">
            <input
              type="checkbox"
              checked={notificationsEnabled}
              onChange={(e) => setNotificationsEnabled(e.target.checked)}
              className="mr-2 h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
            />
            <span className="text-sm text-gray-700">Enable recommendation notifications</span>
          </label>
        </div>

        {/* Error Message */}
        {error && (
          <div className="mb-4 p-3 bg-red-50 border border-red-300 rounded text-red-700 text-sm">
            {error}
          </div>
        )}

        {/* Buttons */}
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={loading}
            className="flex-1 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 font-medium"
          >
            {loading ? 'Adding...' : 'Add League'}
          </button>
          <button
            type="button"
            onClick={onCancel}
            className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 font-medium"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
