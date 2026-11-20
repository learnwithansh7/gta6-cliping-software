export interface Job {
  id: string;
  url: string;
  status: 'queued' | 'downloading' | 'transcribing' | 'layout' | 'scoring' | 'captions' | 'rendering' | 'done' | 'failed';
  stage: string;
  progress: number;
  queue_position?: number;
  log_lines: string[];
  metadata: {
    title?: string;
    duration?: number;
    uploader?: string;
    layout?: {
      layout_type: string;
      has_facecam: boolean;
      split_ratio: number;
      facecam_box?: { x: number; y: number; w: number; h: number };
      gameplay_box?: { x: number; y: number; w: number; h: number };
    };
    [key: string]: any;
  };
  error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScoreBreakdown {
  audio?: {
    score: number;
    mean_rms?: number;
    peak_rms?: number;
  };
  hype?: {
    score: number;
    words?: string[];
  };
  hook?: {
    score: number;
    reason?: string;
  };
  heatmap?: {
    score: number;
  };
  llm?: {
    score: number;
    hook?: number;
    flow?: number;
    value?: number;
    trend?: number;
    reason?: string;
  };
}

export interface ActionCaption {
  text: string;
  time: number;
  duration: number;
}

export interface Clip {
  id: string;
  job_id: string;
  index_num: number;
  start: number;
  end: number;
  duration: number;
  score: number;
  score_breakdown: ScoreBreakdown;
  video_url: string;
  thumb_url: string;
  srt_url: string;
  template: string;
  action_captions: ActionCaption[];
}

export interface Template {
  id: string;
  name: string;
  font_name: string;
  font_size: number;
  primary_color: string;
  highlight_color: string;
}
