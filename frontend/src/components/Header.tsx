import React from 'react';
import { Film, Sparkles, CheckCircle2, AlertCircle, Settings, Youtube } from 'lucide-react';
import { YouTubeStatus } from '../types';

interface HeaderProps {
  health: {
    status?: string;
    ffmpeg?: { installed: boolean; version?: string };
    gemini_api?: { configured: boolean };
    active_job?: string | null;
  } | null;
  onOpenSettings: () => void;
  youtubeStatus?: YouTubeStatus | null;
  onOpenYouTube?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  onOpenSettings,
  youtubeStatus,
  onOpenYouTube,
}) => {
  const isHealthy = health?.ffmpeg?.installed ?? true;

  return (
    <header className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur-md sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3 select-none">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-rose-600 via-pink-600 to-amber-500 flex items-center justify-center shadow-lg shadow-rose-950/50">
            <Film className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-meme text-2xl tracking-wider text-white">GTA CLIPPER</span>
              <span className="text-[10px] uppercase font-bold tracking-widest px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-400 border border-rose-500/30">
                AI Auto-Reels
              </span>
            </div>
            <p className="text-xs text-zinc-400 hidden sm:block">1-Click Split-Screen Shorts with Word Subtitles</p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          {onOpenYouTube && (
            <button
              onClick={onOpenYouTube}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition cursor-pointer ${
                youtubeStatus?.connected
                  ? 'bg-emerald-950/70 border-emerald-500/50 text-emerald-300 hover:bg-emerald-900/60'
                  : 'bg-red-950/60 border-red-500/40 text-red-300 hover:bg-red-900/50'
              }`}
              title={
                youtubeStatus?.connected
                  ? `Connected: ${youtubeStatus.channel?.title || 'YouTube'}`
                  : 'Connect your YouTube Channel'
              }
            >
              <Youtube className="w-3.5 h-3.5 text-red-500" />
              <span className="hidden sm:inline">
                {youtubeStatus?.connected
                  ? youtubeStatus.channel?.title || 'YouTube Connected'
                  : 'Connect YouTube'}
              </span>
            </button>
          )}

          {health && (
            <div className="hidden md:flex items-center space-x-3 text-xs bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-1.5">
              <div className="flex items-center space-x-1.5">
                {isHealthy ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <AlertCircle className="w-3.5 h-3.5 text-amber-400" />
                )}
                <span className="text-zinc-300">FFmpeg</span>
              </div>
              <div className="w-1 h-1 rounded-full bg-zinc-700" />
              <div className="flex items-center space-x-1.5">
                <Sparkles className={`w-3.5 h-3.5 ${health.gemini_api?.configured ? 'text-amber-400' : 'text-zinc-500'}`} />
                <span className="text-zinc-300">
                  {health.gemini_api?.configured ? 'AI Scoring Active' : 'Rule-Based Engine'}
                </span>
              </div>
            </div>
          )}

          <button
            onClick={onOpenSettings}
            className="p-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-300 hover:text-white transition"
            title="Settings & Config"
          >
            <Settings className="w-4 h-4" />
          </button>
        </div>
      </div>
    </header>
  );
};
