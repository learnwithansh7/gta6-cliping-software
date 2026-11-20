import React, { useState } from 'react';
import { X, Key, Cpu, ShieldCheck } from 'lucide-react';

interface SettingsModalProps {
  onClose: () => void;
  geminiKey: string;
  onSaveGeminiKey: (key: string) => void;
  whisperModel: string;
  onChangeWhisperModel: (model: string) => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  onClose,
  geminiKey,
  onSaveGeminiKey,
  whisperModel,
  onChangeWhisperModel,
}) => {
  const [keyInput, setKeyInput] = useState(geminiKey);

  const handleSave = () => {
    onSaveGeminiKey(keyInput);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl max-w-md w-full shadow-2xl p-6 space-y-5">
        <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
          <h3 className="text-base font-bold text-white flex items-center space-x-2">
            <span>Pipeline Settings</span>
          </h3>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Whisper Model Selector */}
        <div className="space-y-2">
          <label className="text-xs font-semibold text-zinc-300 flex items-center space-x-1.5">
            <Cpu className="w-4 h-4 text-rose-400" />
            <span>Whisper Speech Model (CPU int8)</span>
          </label>
          <select
            value={whisperModel}
            onChange={(e) => onChangeWhisperModel(e.target.value)}
            className="w-full bg-zinc-950 border border-zinc-800 rounded-xl px-3 py-2 text-white text-xs"
          >
            <option value="tiny">tiny (Ultra fast, lowest RAM ~500MB)</option>
            <option value="base">base (Recommended - high speed & good accuracy ~1GB)</option>
            <option value="small">small (Maximum accuracy, ~2GB RAM)</option>
          </select>
          <p className="text-[11px] text-zinc-500">
            Runs offline locally on CPU using int8 quantization. No GPU required.
          </p>
        </div>

        {/* Gemini API Key */}
        <div className="space-y-2">
          <label className="text-xs font-semibold text-zinc-300 flex items-center space-x-1.5">
            <Key className="w-4 h-4 text-amber-400" />
            <span>Optional Free Gemini API Key</span>
          </label>
          <input
            type="password"
            placeholder="AIzaSy..."
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
            className="w-full bg-zinc-950 border border-zinc-800 rounded-xl px-3 py-2 text-white text-xs font-mono"
          />
          <p className="text-[11px] text-zinc-500">
            Zero API keys required by default. Adding a free Gemini key provides AI Hook/Flow virality rating and custom meme captions.
          </p>
        </div>

        {/* Disclaimer / Compliance */}
        <div className="p-3 bg-zinc-950 border border-zinc-800 rounded-xl text-[11px] text-zinc-400 flex items-start space-x-2">
          <ShieldCheck className="w-4 h-4 text-zinc-500 shrink-0 mt-0.5" />
          <span>
            Compliance notice: Only clip content you own or have permission to use. Generated clips are saved locally in <code className="text-zinc-300">data/outputs/</code>.
          </span>
        </div>

        <div className="flex justify-end space-x-3 pt-3 border-t border-zinc-800">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition"
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            className="px-5 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white transition shadow-lg shadow-rose-950/40"
          >
            Save Settings
          </button>
        </div>
      </div>
    </div>
  );
};
