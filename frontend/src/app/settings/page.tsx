/**
 * Settings Page
 *
 * User settings and preferences.
 * Currently a placeholder for future features:
 * - Notification preferences
 * - Display preferences
 * - Default league selection
 * - Export/import configurations
 */

'use client';

export default function SettingsPage() {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
              <p className="text-sm text-gray-600">Manage your preferences and account settings</p>
            </div>
            <nav className="flex gap-4">
              <a href="/dashboard" className="text-gray-600 hover:text-gray-900">Dashboard</a>
              <a href="/leagues" className="text-gray-600 hover:text-gray-900">Leagues</a>
              <a href="/settings" className="text-blue-600 font-medium">Settings</a>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-4xl mx-auto px-4 py-8">
        {/* Coming Soon Notice */}
        <div className="border border-blue-300 rounded-lg p-12 bg-blue-50 text-center mb-8">
          <div className="text-4xl mb-4">⚙️</div>
          <h2 className="text-2xl font-semibold text-gray-900 mb-2">Settings Coming Soon</h2>
          <p className="text-gray-600 mb-4">
            We're working on adding customizable settings and preferences. Check back soon!
          </p>
        </div>

        {/* Planned Features */}
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold mb-4">Planned Features</h3>
          <div className="space-y-4">
            <SettingPreview
              icon="🔔"
              title="Notification Preferences"
              description="Configure when and how you receive recommendation updates"
              status="Planned"
            />
            <SettingPreview
              icon="🎨"
              title="Display Preferences"
              description="Customize the dashboard layout, theme, and display options"
              status="Planned"
            />
            <SettingPreview
              icon="⚡"
              title="Default League"
              description="Set your default league to show when opening the app"
              status="Planned"
            />
            <SettingPreview
              icon="📊"
              title="Scoring Settings"
              description="Configure scoring preferences (PPR, Half-PPR, Standard)"
              status="Planned"
            />
            <SettingPreview
              icon="🔒"
              title="Privacy & Security"
              description="Manage your data privacy and security settings"
              status="Planned"
            />
            <SettingPreview
              icon="💾"
              title="Export/Import"
              description="Export recommendations or import league configurations"
              status="Planned"
            />
          </div>
        </div>

        {/* Feedback Section */}
        <div className="mt-8 bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold mb-2">Have Suggestions?</h3>
          <p className="text-sm text-gray-600 mb-4">
            We'd love to hear what features would be most helpful for your fantasy football strategy.
          </p>
          <a
            href="https://github.com/anthropics/claude-code/issues"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-block px-4 py-2 bg-gray-800 text-white rounded-lg hover:bg-gray-700 font-medium text-sm"
          >
            Share Feedback
          </a>
        </div>

        {/* Current Version Info */}
        <div className="mt-8 text-center text-sm text-gray-500">
          <p>Fantasy Football 2025 v0.1.0</p>
          <p className="text-xs mt-1">Backend API v1 • Feature 005</p>
        </div>
      </main>
    </div>
  );
}

// ============================================================================
// Setting Preview Component
// ============================================================================

function SettingPreview({
  icon,
  title,
  description,
  status,
}: {
  icon: string;
  title: string;
  description: string;
  status: string;
}) {
  return (
    <div className="border-b border-gray-200 pb-4 last:border-b-0 last:pb-0">
      <div className="flex items-start gap-4">
        <div className="text-3xl">{icon}</div>
        <div className="flex-1">
          <div className="flex items-center justify-between mb-1">
            <h4 className="font-medium text-gray-900">{title}</h4>
            <span className="px-2 py-1 text-xs font-medium rounded bg-yellow-100 text-yellow-700">
              {status}
            </span>
          </div>
          <p className="text-sm text-gray-600">{description}</p>
        </div>
      </div>
    </div>
  );
}
