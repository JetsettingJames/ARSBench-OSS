export function Footer() {
  return (
    <footer className="bg-navy-800 text-navy-200 py-8 mt-auto">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col md:flex-row justify-between items-center">
          <div className="text-center md:text-left mb-4 md:mb-0">
            <h3 className="font-serif text-lg font-semibold text-white">
              ARSBench
            </h3>
            <p className="text-sm mt-1">
              Agent Resilience Score Benchmark
            </p>
          </div>
          
          <div className="text-center md:text-right text-sm">
            <p>
              Measuring how AI agents handle tool failures
            </p>
            <p className="mt-1 text-navy-400">
              Stress testing at 0%, 20%, 40%, 60%, and 80% fault intensity
            </p>
          </div>
        </div>
        
        <div className="mt-6 pt-6 border-t border-navy-700 text-center text-sm text-navy-400">
          <p>
            Built for reproducible, deterministic agent evaluation
          </p>
        </div>
      </div>
    </footer>
  );
}
