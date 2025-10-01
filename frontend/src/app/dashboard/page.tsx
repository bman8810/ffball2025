/**
 * Dashboard Page
 *
 * Main application page showing waiver and trade recommendations.
 * Features:
 * - League selector dropdown
 * - Tabs for waiver wire and trade recommendations
 * - Refresh button to force new recommendations
 * - Loading and error states
 */

'use client';

import { useState, useEffect } from 'react';
import LeagueSelector from '../../components/LeagueSelector';
import WaiverList from '../../components/WaiverList';
import TradeList from '../../components/TradeList';
import {
  getWaiverRecommendations,
  getTradeRecommendations,
  getErrorMessage,
  type LeagueConfig,
  type WaiverRecommendation,
  type TradeRecommendation,
} from '../../services/api-client';

type TabType = 'waiver' | 'trade';

export default function DashboardPage() {
  // State
  const [selectedLeague, setSelectedLeague] = useState<LeagueConfig | null>(null);
  const [activeTab, setActiveTab] = useState<TabType>('waiver');

  // Waiver recommendations state
  const [waiverRecs, setWaiverRecs] = useState<WaiverRecommendation[]>([]);
  const [waiverLoading, setWaiverLoading] = useState(false);
  const [waiverError, setWaiverError] = useState<string | null>(null);
  const [waiverMetadata, setWaiverMetadata] = useState<any>(null);

  // Trade recommendations state
  const [tradeRecs, setTradeRecs] = useState<TradeRecommendation[]>([]);
  const [tradeLoading, setTradeLoading] = useState(false);
  const [tradeError, setTradeError] = useState<string | null>(null);
  const [tradeMetadata, setTradeMetadata] = useState<any>(null);

  // Fetch waiver recommendations
  const fetchWaiverRecs = async (forceRefresh = false) => {
    if (!selectedLeague) return;

    setWaiverLoading(true);
    setWaiverError(null);

    try {
      const response = await getWaiverRecommendations({
        leagueId: selectedLeague.league_id,
        platform: selectedLeague.platform,
        userTeamId: 'default_team', // TODO: Get actual user team ID
        maxResults: 10,
        forceRefresh,
      });

      setWaiverRecs(response.recommendations);
      setWaiverMetadata(response.metadata);
    } catch (error) {
      setWaiverError(getErrorMessage(error));
    } finally {
      setWaiverLoading(false);
    }
  };

  // Fetch trade recommendations
  const fetchTradeRecs = async (forceRefresh = false) => {
    if (!selectedLeague) return;

    setTradeLoading(true);
    setTradeError(null);

    try {
      const response = await getTradeRecommendations({
        leagueId: selectedLeague.league_id,
        platform: selectedLeague.platform,
        userTeamId: 'default_team', // TODO: Get actual user team ID
        maxResults: 5,
        forceRefresh,
      });

      setTradeRecs(response.recommendations);
      setTradeMetadata(response.metadata);
    } catch (error) {
      setTradeError(getErrorMessage(error));
    } finally {
      setTradeLoading(false);
    }
  };

  // Fetch recommendations when league changes or tab switches
  useEffect(() => {
    if (selectedLeague) {
      if (activeTab === 'waiver') {
        fetchWaiverRecs();
      } else {
        fetchTradeRecs();
      }
    }
  }, [selectedLeague, activeTab]);

  // Handle refresh
  const handleRefresh = () => {
    if (activeTab === 'waiver') {
      fetchWaiverRecs(true);
    } else {
      fetchTradeRecs(true);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Fantasy Football Recommendations</h1>
              <p className="text-sm text-gray-600">AI-powered waiver wire and trade analysis</p>
            </div>
            <nav className="flex gap-4">
              <a href="/dashboard" className="text-blue-600 font-medium">Dashboard</a>
              <a href="/leagues" className="text-gray-600 hover:text-gray-900">Leagues</a>
              <a href="/settings" className="text-gray-600 hover:text-gray-900">Settings</a>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 py-8">
        {/* League Selector & Controls */}
        <div className="mb-6 flex items-center justify-between">
          <LeagueSelector
            selectedLeagueId={selectedLeague?.id || null}
            onSelectLeague={setSelectedLeague}
            className="flex-1 max-w-md"
          />

          {selectedLeague && (
            <div className="flex items-center gap-3">
              {/* Cache Status */}
              {activeTab === 'waiver' && waiverMetadata && (
                <div className="text-xs text-gray-600">
                  {waiverMetadata.cache_hit ? (
                    <span className="flex items-center">
                      <span className="inline-block w-2 h-2 bg-green-500 rounded-full mr-1"></span>
                      Cached
                    </span>
                  ) : (
                    <span className="flex items-center">
                      <span className="inline-block w-2 h-2 bg-blue-500 rounded-full mr-1"></span>
                      Fresh
                    </span>
                  )}
                </div>
              )}
              {activeTab === 'trade' && tradeMetadata && (
                <div className="text-xs text-gray-600">
                  {tradeMetadata.cache_hit ? (
                    <span className="flex items-center">
                      <span className="inline-block w-2 h-2 bg-green-500 rounded-full mr-1"></span>
                      Cached
                    </span>
                  ) : (
                    <span className="flex items-center">
                      <span className="inline-block w-2 h-2 bg-blue-500 rounded-full mr-1"></span>
                      Fresh
                    </span>
                  )}
                </div>
              )}

              {/* Refresh Button */}
              <button
                onClick={handleRefresh}
                disabled={activeTab === 'waiver' ? waiverLoading : tradeLoading}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed text-sm font-medium transition-colors"
              >
                {(activeTab === 'waiver' ? waiverLoading : tradeLoading) ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
          )}
        </div>

        {/* Tabs */}
        {selectedLeague && (
          <div className="mb-6">
            <div className="border-b border-gray-200">
              <nav className="-mb-px flex space-x-8">
                <button
                  onClick={() => setActiveTab('waiver')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                    activeTab === 'waiver'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  Waiver Wire
                  {waiverRecs.length > 0 && (
                    <span className="ml-2 bg-blue-100 text-blue-600 px-2 py-0.5 rounded-full text-xs">
                      {waiverRecs.length}
                    </span>
                  )}
                </button>
                <button
                  onClick={() => setActiveTab('trade')}
                  className={`py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                    activeTab === 'trade'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  Trade Opportunities
                  {tradeRecs.length > 0 && (
                    <span className="ml-2 bg-blue-100 text-blue-600 px-2 py-0.5 rounded-full text-xs">
                      {tradeRecs.length}
                    </span>
                  )}
                </button>
              </nav>
            </div>
          </div>
        )}

        {/* Content */}
        {!selectedLeague ? (
          <div className="border border-gray-300 rounded-lg p-12 bg-white text-center text-gray-500">
            <div className="text-4xl mb-4">🏈</div>
            <h3 className="font-semibold text-lg mb-2">Select a League to Get Started</h3>
            <p className="text-sm mb-4">
              Choose a league from the dropdown above to view recommendations.
            </p>
            <a
              href="/leagues"
              className="inline-block px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 font-medium"
            >
              Add Your First League
            </a>
          </div>
        ) : (
          <div className="bg-white rounded-lg shadow-sm p-6">
            {activeTab === 'waiver' ? (
              <WaiverList
                recommendations={waiverRecs}
                loading={waiverLoading}
                error={waiverError}
                onRefresh={() => fetchWaiverRecs(true)}
              />
            ) : (
              <TradeList
                recommendations={tradeRecs}
                loading={tradeLoading}
                error={tradeError}
                onRefresh={() => fetchTradeRecs(true)}
              />
            )}
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="bg-white border-t mt-12">
        <div className="max-w-7xl mx-auto px-4 py-6 text-center text-sm text-gray-600">
          <p>Fantasy Football 2025 - AI-Powered Recommendations</p>
          <p className="text-xs text-gray-500 mt-1">
            Data refreshes hourly • Powered by Sleeper & ESPN APIs
          </p>
        </div>
      </footer>
    </div>
  );
}
