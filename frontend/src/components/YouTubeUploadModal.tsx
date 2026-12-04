import React, { useEffect, useRef, useState } from 'react';
import {
  X,
  Youtube,
  Sparkles,
  Upload,
  Loader2,
  CheckCircle2,
  ExternalLink,
  KeyRound,
  LogOut,
  Calendar,
} from 'lucide-react';
import { Clip, YouTubeStatus } from '../types';

interface YouTubeUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  clip: Clip | null;
  youtubeStatus: YouTubeStatus | null;
  onRefreshStatus: () => Promise<void>;
  onUploaded: (clipId: string, youtubeUrl: string, videoId: string, title: string) => void;
}

const AI_MODELS = [
  { id: 'duck', label: '🦆 Duck.ai (Instant, No Login)' },
  { id: 'gemini', label: '✨ Gemini (Free Web)' },
  { id: 'chatgpt', label: '🤖 ChatGPT (Free Web)' },
  { id: 'claude', label: '🧠 Claude (Free Web)' },
];

export const YouTubeUploadModal: React.FC<YouTubeUploadModalProps> = ({
  isOpen,
  onClose,
  clip,
  youtubeStatus,
  onRefreshStatus,
  onUploaded,
}) => {
  const [aiModel, setAiModel] = useState<string>('duck');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [tagsText, setTagsText] = useState('shorts, gaming, viral, gta5');
  const [privacy, setPrivacy] = useState<'private' | 'unlisted' | 'public'>('private');
  const [scheduleAt, setScheduleAt] = useState('');

  const [isGenerating, setIsGenerating] = useState(false);
  const [aiUsed, setAiUsed] = useState<string>('');
  const [isUploading, setIsUploading] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [isUploadingSecret, setIsUploadingSecret] = useState(false);
  const [uploadResult, setUploadResult] = useState<{
    url: string;
    studio_url: string;
    video_id: string;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const secretInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isOpen || !clip) return;
    setUploadResult(null);
    setErrorMsg(null);
    if (clip.youtube_url && clip.youtube_video_id) {
      setUploadResult({
        url: clip.youtube_url,
        studio_url: `https://studio.youtube.com/video/${clip.youtube_video_id}/edit`,
        video_id: clip.youtube_video_id,
      });
    }
    if (youtubeStatus?.connected) {
      handleGenerateWithAI(aiModel);
    }
  }, [isOpen, clip?.id]);

  if (!isOpen) return null;

  const handleGenerateWithAI = async (chosenModel: string = aiModel) => {
    if (!clip) return;
    setIsGenerating(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/jobs/${clip.job_id}/clips/${clip.id}/youtube/suggest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: chosenModel }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to generate AI metadata');
      }
      setTitle(data.title || '');
      setDescription(data.description || '');
      setTagsText(Array.isArray(data.tags) ? data.tags.join(', ') : '');
      setAiUsed(data.ai_provider || chosenModel);
    } catch (err: any) {
      setErrorMsg(err.message || 'AI generation failed');
    } finally {
      setIsGenerating(false);
    }
  };

  const handleUploadClientSecret = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsUploadingSecret(true);
    setErrorMsg(null);
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await fetch('/api/youtube/client-secret', {
        method: 'POST',
        body: form,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Invalid client_secret.json');
      await onRefreshStatus();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to upload client_secret.json');
    } finally {
      setIsUploadingSecret(false);
      if (secretInputRef.current) secretInputRef.current.value = '';
    }
  };

  const handleConnectYouTube = async () => {
    setIsConnecting(true);
    setErrorMsg(null);
    try {
      const res = await fetch('/api/youtube/auth-url');
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not start Google OAuth');

      const popup = window.open(data.auth_url, 'yt_oauth', 'width=540,height=680');
      const listener = async (ev: MessageEvent) => {
        if (ev.data?.type === 'yt-connected') {
          window.removeEventListener('message', listener);
          await onRefreshStatus();
          if (clip) handleGenerateWithAI(aiModel);
          setIsConnecting(false);
        } else if (ev.data?.type === 'yt-error') {
          window.removeEventListener('message', listener);
          setErrorMsg(ev.data.error || 'OAuth cancelled');
          setIsConnecting(false);
        }
      };
      window.addEventListener('message', listener);

      // Fallback polling if popup closed manually
      const timer = setInterval(async () => {
        if (!popup || popup.closed) {
          clearInterval(timer);
          window.removeEventListener('message', listener);
          await onRefreshStatus();
          setIsConnecting(false);
        }
      }, 1000);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to connect YouTube');
      setIsConnecting(false);
    }
  };

  const handleDisconnect = async () => {
    await fetch('/api/youtube/disconnect', { method: 'POST' });
    await onRefreshStatus();
  };

  const handleUploadShort = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!clip || !title.trim()) return;
    setIsUploading(true);
    setErrorMsg(null);
    try {
      const tags = tagsText
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);

      const publishIso = scheduleAt ? new Date(scheduleAt).toISOString() : null;

      const res = await fetch(`/api/jobs/${clip.job_id}/clips/${clip.id}/youtube/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: title.trim(),
          description: description.trim(),
          tags,
          privacy_status: privacy,
          publish_at: publishIso,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'YouTube upload failed');

      setUploadResult({
        url: data.url,
        studio_url: data.studio_url,
        video_id: data.video_id,
      });
      onUploaded(clip.id, data.url, data.video_id, data.title);
    } catch (err: any) {
      setErrorMsg(err.message || 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl w-full max-w-xl shadow-2xl overflow-hidden max-h-[92vh] flex flex-col">
        {/* Header */}
        <div className="px-5 py-4 border-b border-zinc-800 flex items-center justify-between bg-zinc-950/70">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-red-600/20 border border-red-500/40 flex items-center justify-center">
              <Youtube className="w-4 h-4 text-red-500" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">
                {clip ? `Upload Reel #${clip.index_num} to YouTube Shorts` : 'YouTube Channel Setup'}
              </h3>
              <p className="text-[11px] text-zinc-400">
                Free Web AI writes Title, Description & Tags automatically
              </p>
            </div>
          </div>
          <button onClick={onClose} className="p-1.5 text-zinc-400 hover:text-white rounded-lg hover:bg-zinc-800">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-4 text-xs">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-950/70 border border-rose-500/40 text-rose-300">
              {errorMsg}
            </div>
          )}

          {/* Connected Channel Banner */}
          {youtubeStatus?.connected && youtubeStatus.channel ? (
            <div className="flex items-center justify-between p-3 rounded-xl bg-emerald-950/40 border border-emerald-500/30">
              <div className="flex items-center space-x-3">
                {youtubeStatus.channel.thumbnail ? (
                  <img
                    src={youtubeStatus.channel.thumbnail}
                    alt={youtubeStatus.channel.title}
                    className="w-9 h-9 rounded-full border border-emerald-500/40"
                  />
                ) : (
                  <Youtube className="w-6 h-6 text-red-500" />
                )}
                <div>
                  <div className="font-bold text-white flex items-center space-x-1.5">
                    <span>{youtubeStatus.channel.title}</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300">
                      Connected
                    </span>
                  </div>
                  <div className="text-[11px] text-zinc-400">
                    {youtubeStatus.channel.custom_url || youtubeStatus.channel.id}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={handleDisconnect}
                className="px-2.5 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 flex items-center space-x-1"
              >
                <LogOut className="w-3 h-3" />
                <span>Disconnect</span>
              </button>
            </div>
          ) : (
            /* Not Connected Flow */
            <div className="p-4 rounded-xl bg-zinc-950 border border-zinc-800 space-y-3">
              <div className="font-bold text-white flex items-center space-x-2">
                <KeyRound className="w-4 h-4 text-amber-400" />
                <span>Connect Your YouTube Channel</span>
              </div>

              {!youtubeStatus?.has_client_secret ? (
                <div className="space-y-2.5 text-zinc-400 leading-relaxed">
                  <p>
                    To upload directly to your channel, upload your free Google OAuth{' '}
                    <code className="text-zinc-200 bg-zinc-900 px-1.5 py-0.5 rounded">client_secret.json</code>{' '}
                    (YouTube Data API v3, redirect URI:{' '}
                    <code className="text-amber-300 bg-zinc-900 px-1.5 py-0.5 rounded">
                      http://localhost:8000/api/youtube/callback
                    </code>
                    ):
                  </p>
                  <input
                    ref={secretInputRef}
                    type="file"
                    accept=".json"
                    onChange={handleUploadClientSecret}
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => secretInputRef.current?.click()}
                    disabled={isUploadingSecret}
                    className="w-full py-2.5 px-4 rounded-xl bg-amber-500 hover:bg-amber-400 text-black font-bold flex items-center justify-center space-x-2 transition"
                  >
                    {isUploadingSecret ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                    <span>{isUploadingSecret ? 'Saving...' : 'Upload client_secret.json'}</span>
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-zinc-400">
                    <span className="text-emerald-400 font-semibold">✓ client_secret.json ready.</span> Click below to
                    sign in with your YouTube channel:
                  </p>
                  <button
                    type="button"
                    onClick={handleConnectYouTube}
                    disabled={isConnecting}
                    className="w-full py-2.5 px-4 rounded-xl bg-red-600 hover:bg-red-500 text-white font-bold flex items-center justify-center space-x-2 transition"
                  >
                    {isConnecting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Youtube className="w-4 h-4" />}
                    <span>{isConnecting ? 'Waiting for Google Login...' : 'Connect YouTube Channel'}</span>
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Upload Success Banner */}
          {uploadResult && (
            <div className="p-4 rounded-xl bg-emerald-950/60 border border-emerald-500/40 space-y-2.5">
              <div className="flex items-center space-x-2 text-emerald-300 font-bold text-sm">
                <CheckCircle2 className="w-4 h-4" />
                <span>Uploaded to YouTube Shorts!</span>
              </div>
              <div className="flex flex-wrap gap-2">
                <a
                  href={uploadResult.url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-bold inline-flex items-center space-x-1.5"
                >
                  <Youtube className="w-3.5 h-3.5" />
                  <span>Watch Short</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
                <a
                  href={uploadResult.studio_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 font-semibold inline-flex items-center space-x-1.5"
                >
                  <span>Open in YouTube Studio</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </div>
          )}

          {/* Metadata & Upload Form (shown when a clip is selected and channel is connected) */}
          {clip && youtubeStatus?.connected && (
            <form onSubmit={handleUploadShort} className="space-y-3.5">
              {/* Free AI Generator Bar */}
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 p-2.5 rounded-xl bg-zinc-950 border border-zinc-800">
                <select
                  value={aiModel}
                  onChange={(e) => setAiModel(e.target.value)}
                  className="flex-1 bg-zinc-900 border border-zinc-800 rounded-lg px-2.5 py-1.5 text-zinc-200 text-xs focus:outline-none"
                >
                  {AI_MODELS.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => handleGenerateWithAI(aiModel)}
                  disabled={isGenerating}
                  className="px-3 py-1.5 rounded-lg bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 text-white font-bold flex items-center justify-center space-x-1.5 shrink-0 disabled:opacity-50"
                >
                  {isGenerating ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="w-3.5 h-3.5" />
                  )}
                  <span>{isGenerating ? 'Writing with AI...' : 'Generate Title & Desc'}</span>
                </button>
              </div>

              {aiUsed && (
                <div className="text-[11px] text-zinc-500">
                  Generated using: <span className="text-emerald-400 font-mono">{aiUsed}</span>
                </div>
              )}

              <div>
                <label className="block text-[11px] font-bold uppercase text-zinc-400 mb-1">
                  Short Title (max 100 chars)
                </label>
                <input
                  type="text"
                  maxLength={100}
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Insane GTA 5 Moment! #shorts"
                  className="w-full px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-white focus:border-rose-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase text-zinc-400 mb-1">
                  Description
                </label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Watch till the end! #shorts #gaming"
                  className="w-full px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-white focus:border-rose-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase text-zinc-400 mb-1">
                  Tags (comma-separated)
                </label>
                <input
                  type="text"
                  value={tagsText}
                  onChange={(e) => setTagsText(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-white focus:border-rose-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-zinc-400 mb-1">
                    Visibility
                  </label>
                  <select
                    value={privacy}
                    onChange={(e) => setPrivacy(e.target.value as any)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-white focus:outline-none"
                  >
                    <option value="private">Private (Draft)</option>
                    <option value="unlisted">Unlisted</option>
                    <option value="public">Public (Immediate)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-bold uppercase text-zinc-400 mb-1 flex items-center space-x-1">
                    <Calendar className="w-3 h-3" />
                    <span>Schedule (Optional)</span>
                  </label>
                  <input
                    type="datetime-local"
                    value={scheduleAt}
                    onChange={(e) => setScheduleAt(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-white focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isUploading || isGenerating || !title.trim()}
                className="w-full py-3 rounded-xl bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white font-bold text-sm flex items-center justify-center space-x-2 shadow-lg shadow-red-950/40 transition"
              >
                {isUploading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Uploading to YouTube...</span>
                  </>
                ) : (
                  <>
                    <Youtube className="w-4 h-4" />
                    <span>Upload Short to YouTube</span>
                  </>
                )}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
