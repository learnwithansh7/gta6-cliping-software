import React, { useState } from 'react';
import { X, Crown, Zap, Sparkles, CheckCircle2, ShieldCheck, Key, ArrowRight, Copy, Check, MessageSquare } from 'lucide-react';

interface VipUpgradeModalProps {
  isOpen: boolean;
  onClose: () => void;
  userId: string;
  isVip: boolean;
  vipDetails?: {
    plan_type?: string;
    expires_at?: string;
    days_left?: number;
    key?: string;
  } | null;
  onActivated?: () => void;
}

export const VipUpgradeModal: React.FC<VipUpgradeModalProps> = ({
  isOpen,
  onClose,
  userId,
  isVip,
  vipDetails,
  onActivated,
}) => {
  const [selectedPlan, setSelectedPlan] = useState<'weekly' | 'monthly'>('monthly');
  const [inputKey, setInputKey] = useState('');
  const [isActivating, setIsActivating] = useState(false);
  const [activationError, setActivationError] = useState<string | null>(null);
  const [activationSuccess, setActivationSuccess] = useState<string | null>(null);
  const [copiedUpi, setCopiedUpi] = useState(false);

  if (!isOpen) return null;

  const upiId = 'BHARATPE.9V0D0K0U8W858318@unitype';
  const planPrice = selectedPlan === 'weekly' ? '₹49' : '₹149';
  const planDuration = selectedPlan === 'weekly' ? '7 Days' : '30 Days';

  const handleCopyUpi = () => {
    navigator.clipboard.writeText(upiId);
    setCopiedUpi(true);
    setTimeout(() => setCopiedUpi(false), 2000);
  };

  const handleActivateKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputKey.trim()) return;

    setIsActivating(true);
    setActivationError(null);
    setActivationSuccess(null);

    try {
      const res = await fetch('/api/license/activate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-User-Id': userId,
        },
        body: JSON.stringify({ key: inputKey.trim() }),
      });

      const data = await res.json();
      if (!res.ok) {
        setActivationError(data.detail || 'Invalid or expired VIP Key.');
      } else {
        setActivationSuccess(`👑 VIP Activated! Plan valid for ${data.days_left} days.`);
        setInputKey('');
        if (onActivated) {
          setTimeout(() => {
            onActivated();
          }, 1500);
        }
      }
    } catch (err: any) {
      setActivationError(err.message || 'Network error activating key.');
    } finally {
      setIsActivating(false);
    }
  };

  const whatsappMessage = encodeURIComponent(
    `Hey! I have paid ${planPrice} for GTA Clipper VIP (${planDuration} Pass). Here is my payment screenshot for verification. Please send my VIP Key.`
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-fade-in">
      <div className="bg-zinc-900 border border-amber-500/40 rounded-2xl w-full max-w-2xl max-h-[92vh] flex flex-col shadow-2xl shadow-amber-950/50 overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-zinc-800 flex items-center justify-between bg-gradient-to-r from-zinc-950 via-zinc-900 to-amber-950/30">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-rose-500 flex items-center justify-center shadow-lg shadow-amber-950/50 text-black">
              <Crown className="w-6 h-6 text-black fill-current" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-xl font-bold text-white tracking-wide">GTA Clipper VIP</h2>
                <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-400 border border-amber-500/40 text-[11px] font-bold uppercase tracking-wider">
                  Pro Access
                </span>
              </div>
              <p className="text-xs text-zinc-400">Unlock unlimited viral reels, 1080p Ultra HD & zero wait times</p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-2 rounded-lg bg-zinc-800/80 hover:bg-zinc-700 text-zinc-400 hover:text-white transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="p-6 overflow-y-auto space-y-6">
          {/* Active VIP Banner if user is already VIP */}
          {isVip && vipDetails && (
            <div className="bg-gradient-to-r from-amber-950/50 via-zinc-900 to-emerald-950/50 border border-amber-500/50 rounded-xl p-4 flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <div className="w-8 h-8 rounded-lg bg-amber-500/20 flex items-center justify-center text-amber-400">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-amber-300">Active VIP Member</h4>
                  <p className="text-xs text-zinc-400">
                    Plan: <span className="text-white capitalize">{vipDetails.plan_type || 'Monthly'}</span> • {vipDetails.days_left || 0} days remaining
                  </p>
                </div>
              </div>
              <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-semibold">
                Active
              </span>
            </div>
          )}

          {/* Pricing Selector */}
          <div>
            <label className="text-xs font-semibold text-zinc-400 uppercase tracking-wider block mb-2">
              1. Choose Your Plan
            </label>
            <div className="grid grid-cols-2 gap-3">
              {/* Weekly */}
              <button
                type="button"
                onClick={() => setSelectedPlan('weekly')}
                className={`p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                  selectedPlan === 'weekly'
                    ? 'border-amber-500 bg-amber-500/10 shadow-lg shadow-amber-950/30'
                    : 'border-zinc-800 bg-zinc-950/60 hover:border-zinc-700'
                }`}
              >
                <div className="flex items-center justify-between w-full mb-1">
                  <span className="text-xs font-semibold text-zinc-300">Weekly Pass</span>
                  <Zap className={`w-4 h-4 ${selectedPlan === 'weekly' ? 'text-amber-400' : 'text-zinc-500'}`} />
                </div>
                <div className="text-2xl font-black text-white">₹49</div>
                <div className="text-[11px] text-zinc-400 mt-1">7 Days • 1080p HD</div>
              </button>

              {/* Monthly */}
              <button
                type="button"
                onClick={() => setSelectedPlan('monthly')}
                className={`relative p-4 rounded-xl border text-left transition flex flex-col justify-between ${
                  selectedPlan === 'monthly'
                    ? 'border-amber-400 bg-amber-500/15 shadow-xl shadow-amber-950/40 ring-1 ring-amber-400/50'
                    : 'border-zinc-800 bg-zinc-950/60 hover:border-zinc-700'
                }`}
              >
                <div className="absolute -top-2.5 right-3 bg-gradient-to-r from-amber-500 to-rose-500 text-black text-[9px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full shadow">
                  Most Popular
                </div>
                <div className="flex items-center justify-between w-full mb-1">
                  <span className="text-xs font-semibold text-amber-300">Monthly VIP</span>
                  <Crown className="w-4 h-4 text-amber-400" />
                </div>
                <div className="text-2xl font-black text-white">₹149</div>
                <div className="text-[11px] text-zinc-300 mt-1">30 Days • Unlimited Reels (₹5/day)</div>
              </button>
            </div>
          </div>

          {/* VIP Features List */}
          <div className="bg-zinc-950 border border-zinc-800/80 rounded-xl p-4">
            <h4 className="text-xs font-semibold text-zinc-300 uppercase tracking-wider mb-2.5 flex items-center space-x-1.5">
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span>What You Get with VIP:</span>
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-zinc-300">
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <span><strong>Unlimited</strong> AI Generations Daily</span>
              </div>
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <span><strong>1080p 60FPS</strong> High-Bitrate Export</span>
              </div>
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <span><strong>#1 Priority Queue</strong> (Zero Waiting)</span>
              </div>
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <span>All Meme Captions & Layouts</span>
              </div>
            </div>
          </div>

          {/* Payment & QR Section */}
          <div className="border border-zinc-800 rounded-xl p-4 bg-zinc-950/70 space-y-4">
            <label className="text-xs font-semibold text-zinc-400 uppercase tracking-wider block">
              2. Scan & Pay ({planPrice}) via Any UPI App
            </label>

            <div className="flex flex-col sm:flex-row items-center gap-5">
              {/* Real UPI QR Code */}
              <div className="relative p-2 bg-white rounded-xl shadow-xl border border-zinc-200 flex-shrink-0">
                <img
                  src="/upi_qr.jpg"
                  alt="UPI QR Scanner"
                  className="w-40 h-40 object-contain rounded-lg"
                />
                <div className="absolute -bottom-2 inset-x-0 mx-auto w-max bg-emerald-600 text-white text-[9px] font-bold px-2 py-0.5 rounded-full shadow">
                  Verified UPI Merchant
                </div>
              </div>

              {/* Instructions & Actions */}
              <div className="flex-1 space-y-3 text-xs w-full">
                <p className="text-zinc-300 leading-relaxed">
                  Open <strong>Google Pay</strong>, <strong>PhonePe</strong>, or <strong>Paytm</strong> on your phone and scan this QR code to pay <span className="font-bold text-amber-400">{planPrice}</span>.
                </p>

                {/* UPI ID Copy button */}
                <div className="flex items-center space-x-2">
                  <div className="flex-1 bg-zinc-900 border border-zinc-800 rounded-lg px-2.5 py-1.5 font-mono text-[11px] text-zinc-300 truncate">
                    {upiId}
                  </div>
                  <button
                    type="button"
                    onClick={handleCopyUpi}
                    className="px-2.5 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 rounded-lg transition flex items-center space-x-1"
                  >
                    {copiedUpi ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedUpi ? 'Copied' : 'Copy'}</span>
                  </button>
                </div>

                {/* WhatsApp Step button */}
                <a
                  href={`https://wa.me/?text=${whatsappMessage}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-full py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium flex items-center justify-center space-x-2 transition shadow-lg shadow-emerald-950/40 cursor-pointer"
                >
                  <MessageSquare className="w-4 h-4 fill-current" />
                  <span>Send Screenshot on WhatsApp</span>
                </a>
                <p className="text-[10px] text-zinc-500 text-center">
                  After payment, tap above to send screenshot and receive your VIP Key instantly!
                </p>
              </div>
            </div>
          </div>

          {/* Step 3: Redeem Key */}
          <div className="border border-amber-500/30 rounded-xl p-4 bg-gradient-to-b from-amber-950/20 to-zinc-950 space-y-3">
            <label className="text-xs font-semibold text-amber-300 uppercase tracking-wider block flex items-center space-x-1.5">
              <Key className="w-4 h-4 text-amber-400" />
              <span>3. Enter Your VIP Activation Key</span>
            </label>

            <form onSubmit={handleActivateKey} className="flex flex-col sm:flex-row gap-2">
              <input
                type="text"
                placeholder="e.g. VIP-30D-8F2A"
                value={inputKey}
                onChange={(e) => setInputKey(e.target.value)}
                className="flex-1 bg-zinc-900 border border-zinc-700 focus:border-amber-400 focus:ring-1 focus:ring-amber-400 rounded-xl px-3.5 py-2.5 text-sm font-mono text-white tracking-widest uppercase placeholder:normal-case placeholder:text-zinc-500 outline-none"
              />
              <button
                type="submit"
                disabled={isActivating || !inputKey.trim()}
                className="px-5 py-2.5 bg-gradient-to-r from-amber-500 to-rose-500 hover:from-amber-400 hover:to-rose-400 text-black font-bold text-xs uppercase tracking-wider rounded-xl transition flex items-center justify-center space-x-2 disabled:opacity-50 cursor-pointer shadow-lg shadow-amber-950/40"
              >
                <span>{isActivating ? 'Verifying...' : 'Activate VIP'}</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            {activationError && (
              <p className="text-xs text-rose-400 bg-rose-950/50 border border-rose-800/60 rounded-lg p-2 font-medium">
                ❌ {activationError}
              </p>
            )}

            {activationSuccess && (
              <p className="text-xs text-emerald-400 bg-emerald-950/50 border border-emerald-800/60 rounded-lg p-2 font-medium">
                {activationSuccess}
              </p>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-zinc-800 bg-zinc-950/80 flex items-center justify-between text-xs text-zinc-500">
          <span>Safe & Secure UPI Direct Activation</span>
          <button
            onClick={onClose}
            className="text-zinc-400 hover:text-white transition font-medium"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
