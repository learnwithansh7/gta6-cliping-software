import React, { useState } from 'react';
import { X, Check, RefreshCw, Crosshair } from 'lucide-react';
import { Job } from '../types';

interface LayoutEditorModalProps {
  job: Job;
  onClose: () => void;
  onSaveLayout: (facecamBox: { x: number; y: number; w: number; h: number }) => Promise<void>;
}

export const LayoutEditorModal: React.FC<LayoutEditorModalProps> = ({ job, onClose, onSaveLayout }) => {
  const existingBox = job.metadata?.layout?.facecam_box || { x: 900, y: 20, w: 320, h: 220 };
  const [x, setX] = useState(existingBox.x);
  const [y, setY] = useState(existingBox.y);
  const [w, setW] = useState(existingBox.w);
  const [h, setH] = useState(existingBox.h);
  const [isSaving, setIsSaving] = useState(false);

  const previewUrl = `/api/files/${job.id}/layout_preview.jpg`;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await onSaveLayout({ x: Number(x), y: Number(y), w: Number(w), h: Number(h) });
      onClose();
    } catch (err) {
      alert(`Failed to save layout: ${err}`);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-y-auto shadow-2xl p-6 space-y-5">
        <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
          <div className="flex items-center space-x-2">
            <Crosshair className="w-5 h-5 text-rose-400" />
            <h3 className="text-lg font-bold text-white">Auto Layout & Facecam Detection</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="text-xs text-zinc-400">
          The app automatically detects the streamer's reaction facecam and crops the remaining frame into 1080x1920 split-screen.
          If needed, you can fine-tune the facecam coordinates below.
        </p>

        {/* Layout Preview Frame */}
        <div className="relative bg-black rounded-xl overflow-hidden border border-zinc-800 aspect-video flex items-center justify-center">
          <img
            src={previewUrl}
            alt="Layout Detection Preview"
            className="w-full h-full object-contain"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        </div>

        {/* Coordinate Adjustments */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="text-[10px] uppercase font-bold text-zinc-500">Facecam X (px)</label>
              <input
                type="number"
                value={x}
                onChange={(e) => setX(parseInt(e.target.value) || 0)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-white text-xs mt-1"
              />
            </div>
            <div>
              <label className="text-[10px] uppercase font-bold text-zinc-500">Facecam Y (px)</label>
              <input
                type="number"
                value={y}
                onChange={(e) => setY(parseInt(e.target.value) || 0)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-white text-xs mt-1"
              />
            </div>
            <div>
              <label className="text-[10px] uppercase font-bold text-zinc-500">Width (px)</label>
              <input
                type="number"
                value={w}
                onChange={(e) => setW(parseInt(e.target.value) || 100)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-white text-xs mt-1"
              />
            </div>
            <div>
              <label className="text-[10px] uppercase font-bold text-zinc-500">Height (px)</label>
              <input
                type="number"
                value={h}
                onChange={(e) => setH(parseInt(e.target.value) || 100)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-white text-xs mt-1"
              />
            </div>
          </div>

          <div className="flex justify-end space-x-3 pt-3 border-t border-zinc-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="px-5 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white flex items-center space-x-2 transition shadow-lg shadow-rose-950/40"
            >
              {isSaving ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
              <span>Save & Update Layout</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
