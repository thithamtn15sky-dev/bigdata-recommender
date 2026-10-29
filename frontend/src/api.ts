export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, signal?: AbortSignal): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}/api/v2${path}`, { signal })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError(0, `Không kết nối được backend tại ${API_URL}. Uvicorn đã chạy chưa?`)
  }
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export interface Product {
  item_id: string
  has_metadata: boolean
  title: string | null
  brand: string | null
  price: string | null
  image_url: string | null
  main_category: string | null
  category: string | null
  categories: string[]
  n_ratings: number
  avg_rating: number | null
}
export interface RatingCount { rating: number; count: number }
export interface ProductDetail extends Product {
  rating_distribution: RatingCount[]
  related: (Product & { llr: number })[]
  related_source: string
}
export interface Page<T> { total: number; page: number; limit: number; items: T[] }
export interface BrandCount { brand: string; count: number }
export interface CategoryCount { category: string; count: number }

export interface UserSummary { user_id: string; n_ratings: number; avg_rating: number }
export interface UserDetail extends UserSummary {
  first_date: string
  last_date: string
  n_train: number
  n_test: number
  rating_distribution: RatingCount[]
}
export interface HistoryItem extends Product {
  rating: number
  timestamp: number
  date: string
  split: 'train' | 'test'
}
export interface UserHistory {
  user_id: string
  split: 'all' | 'train' | 'test'
  total: number
  returned: number
  items: HistoryItem[]
}

export interface Because { item_id: string; title: string | null; llr: number }
export interface RecItem extends Product {
  rank: number
  score: number
  in_test_set: boolean
  because: Because[]
}
export interface Recommendations {
  user_id: string
  k: number
  source: 'cco_llr' | 'popularity_fallback'
  history_size: number
  excluded_items: number
  score_note: string
  latency_ms: number
  items: RecItem[]
}

export interface Overview {
  users: number
  products: number
  ratings: number
  products_with_metadata: number
  average_rating: number
  date_min: string
  date_max: string
  recommendation_coverage: { user_coverage: number; eligible_users: number; users_with_recs: number; definition: string; split: string }
  model: { name: string; engine: string; run: string; k: number }
  service: { api: string; recommender_loaded: boolean; indicator_items: number; indicator_nnz: number }
}

export interface ModelMetrics {
  name: 'cco_llr' | 'cooc_count' | 'popularity'
  label: string
  kind: 'mahout' | 'baseline'
  precision_at_5: number
  precision_at_10: number
  recall_at_5: number
  recall_at_10: number
  map_at_10: number
  ndcg_at_10: number
  user_coverage: number
  catalog_coverage_at_10: number
  distinct_items_at_10: number
  eligible_users: number
  hits_at_10: number
}
export interface GridRow {
  run: string
  signal: 'all' | 'positive'
  k: number
  ndcg_at_10: number
  recall_at_10: number
  precision_at_10: number
  map_at_10: number
  catalog_coverage_at_10: number
  cco_seconds: number | null
}
export interface Quality {
  primary_split: { name: string; rule: string | null; eligible_users: number | null; chosen_before_running: boolean }
  models: ModelMetrics[]
  selection: { criterion: string; selected: { signal: string; k: number }; best_on_validation: string }
  validation_grid: GridRow[]
  robustness_global: { rule: string | null; eligible_users: number | null; models: ModelMetrics[] }
  definitions: Record<string, string>
  not_applicable: Record<string, string>
  mllib_reference: { note: string; models: Record<string, { precision_at_10: number; recall_at_10: number; catalog_coverage: number }> } | null
}

export interface PipelineStep {
  key: string
  name: string
  input: number | null
  output: number
  purpose: string
  details: Record<string, unknown>
}
export interface SplitInfo {
  train_rows: number
  test_rows: number
  train_users: number
  train_items: number
  test_users: number
  test_rows_cold_item: number
  test_rows_cold_user: number
  test_relevant_warm_rows: number
  eligible_users: number
  rule: string
  matches_spark_mllib_split?: boolean | null
  cutoff_date?: string
}
export interface RunInfo {
  run: string
  split: string
  signal: string
  k: number
  total_seconds: number
  cco_seconds: number
  executors: number
  app_id: string
  master: string
  finished_at: string
  has_metrics: boolean
}
export interface HdfsLive {
  reachable: boolean
  measured_at: string
  latency_ms?: number
  state?: string
  live_datanodes?: number
  dead_datanodes?: number
  files_total?: number
  blocks_total?: number
  capacity_total?: number
  capacity_used?: number
  error?: string
}
export interface DataOps {
  static: {
    pipeline: PipelineStep[]
    splits: Record<string, SplitInfo> | null
    dataset_checks: Record<string, number> | null
    catalog: { products: number; with_metadata: number; with_image: number; brands: number }
    hdfs_paths: Record<string, string>
    serving_run: string
  }
  runs: RunInfo[]
  live: { hdfs: HdfsLive }
}

export interface Health {
  live: {
    uptime_s: number
    requests_total: number
    errors_total: number
    latency_ms: { p50: number; p95: number; max: number; samples: number; window: number } | null
    measured_at: string
    recommender: {
      loaded: boolean
      run?: string
      engine?: string
      indicator_items?: number
      indicator_nnz?: number
      load_seconds?: number
      self_check?: { available: boolean; users?: number; top10_set_match?: number; match_rate?: number; seed?: number }
    }
    hdfs: { reachable: boolean; latency_ms?: number; error?: string }
  }
  static: {
    versions: { main_cluster: Record<string, string | null>; mahout_cluster: Record<string, string> }
    why_two_spark_clusters: string
    main_cluster_services: { service: string; role: string; container: string | null; mem_limit: string | null; ports: string[] }[]
    mahout_cluster_services: { service: string; container: string | null; mem_limit: string | null; ports: string[] }[]
    spark_defaults: Record<string, string>
    resource_samples: { available: boolean; note?: string; window?: [string, string]; peak_mib?: Record<string, number>; source?: string }
  }
}
