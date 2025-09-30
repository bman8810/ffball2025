export default function Home() {
  return (
    <main className="min-h-screen p-8">
      <h1 className="text-3xl font-bold mb-4">
        Fantasy Football Recommendations
      </h1>
      <p className="text-gray-600">
        Welcome to your AI-powered fantasy football recommendation system.
      </p>
      <div className="mt-8">
        <a
          href="/dashboard"
          className="bg-blue-500 text-white px-6 py-3 rounded-lg hover:bg-blue-600"
        >
          Go to Dashboard
        </a>
      </div>
    </main>
  );
}
