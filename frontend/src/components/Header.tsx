import React from 'react';
import { Film, Sparkles, CheckCircle2, AlertCircle, Settings, Lock, Crown, Key } from 'lucide-react';

interface HeaderProps {
  health: {
    status?: string;
    ffmpeg?: { installed: boolean; version?: string };
    gemini_api?: { configured: boolean };
    active_job?: string | null;
  } | null;
  onOpenSettings: () => void;
  isAdmin?: boolean;
  adminStats?: any;
  onOpenAdmin?: () => void;
  onUnlockAdmin?: () => void;
  isVip?: boolean;
  vipDaysLeft?: number;
  onOpenVipModal?: () => void;
  onOpenKeyGen?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  onOpenSettings,
  isAdmin,
  adminStats,
  onOpenAdmin,
  onUnlockAdmin,
  isVip,
  vipDaysLeft,
  onOpenVipModal,
  onOpenKeyGen,
}) => {
  const isHealthy = health?.ffmpeg?.installed ?? true;
  const [logoClicks, setLogoClicks] = React.useState(0);

  const handleLogoClick = () => {
    const next = logoClicks + 1;
    setLogoClicks(next);
    if (next >= 3) {
      setLogoClicks(0);
      if (onUnlockAdmin) onUnlockAdmin();
    }
  };

  return (
    <header className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur-md sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3 cursor-pointer select-none" onClick={handleLogoClick}>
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
          {/* Admin Live Counter & Key Generator (Visible only to you!) */}
          {isAdmin && (
            <>
              {adminStats && (
                <button
                  onClick={onOpenAdmin}
                  className="flex items-center space-x-2 px-3 py-1.5 rounded-lg bg-emerald-950/90 border border-emerald-500/60 hover:bg-emerald-900/80 text-xs text-emerald-300 font-mono transition shadow-lg shadow-emerald-950/50 cursor-pointer"
                  title="Click to view live analytics"
                >
                  <span className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                  </span>
                  <span className="font-bold">
                    Live: {adminStats.total_visitors || 0} Visitors • {adminStats.total_users || 0} Users
                  </span>
                </button>
              )}

              <button
                onClick={onOpenKeyGen}
                className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-black font-extrabold text-xs transition shadow-lg shadow-amber-950/50 cursor-pointer active:scale-95"
                title="Click to generate VIP keys for paying customers"
              >
                <Key className="w-3.5 h-3.5 fill-current text-black" />
                <span>🔑 Key Gen</span>
              </button>
            </>
          )}

          {/* VIP Upgrade / Active Status Button */}
          {isVip ? (
            <button
              onClick={onOpenVipModal}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-gradient-to-r from-amber-500/20 to-yellow-500/20 border border-amber-400/60 hover:bg-amber-500/30 text-amber-300 text-xs font-bold transition shadow-lg shadow-amber-950/40 cursor-pointer"
              title="Click to view VIP membership details"
            >
              <Crown className="w-3.5 h-3.5 text-amber-400 fill-current" />
              <span>👑 VIP ({vipDaysLeft || 0}d left)</span>
            </button>
          ) : (
            <button
              onClick={onOpenVipModal}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-gradient-to-r from-amber-500 to-rose-500 hover:from-amber-400 hover:to-rose-400 text-black text-xs font-black uppercase tracking-wider transition shadow-lg shadow-amber-950/50 cursor-pointer active:scale-95"
              title="Upgrade to unlock unlimited 1080p reels"
            >
              <Crown className="w-3.5 h-3.5 text-black fill-current" />
              <span>👑 Upgrade to VIP</span>
            </button>
          )}

          <div className="hidden sm:flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg bg-zinc-900 border border-zinc-800 text-[11px] text-zinc-400 font-mono">
            <Lock className="w-3 h-3 text-emerald-400" />
            <span>Private Workspace</span>
          </div>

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
