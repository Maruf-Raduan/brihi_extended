/** Shapes returned by the backend (agri 0.3.x). Numbers can arrive as strings for NUMERIC columns, so format with `num()`. */

export type Season = "Aus" | "Aman" | "Boro";
export type LandType = "HL" | "MHL" | "MLL" | "LL" | "VLL";
export type Lang = "bn" | "en";
export type PercolationScenario = "low" | "typical" | "high";
export type StressNeed = "salinity" | "drought" | "flood" | "cold" | "tidal" | "haor" | "char";

export interface User {
  id: string;
  phone: string;
  full_name: string;
  language: Lang;
  is_active?: boolean;
}

export interface AuthResult {
  access_token: string;
  token_type: "bearer";
  user?: User;
}

export interface Land {
  id: string;
  user_id: string;
  name: string;
  latitude: number;
  longitude: number;
  area_decimal: number;
  land_type: LandType | null;
  soil_type_id: string | null;
  percolation_mm_day: number | null;
  bund_height_mm: number | null;
  elevation_m: number | null;
  aez_no: number | null;
  aez_status: string | null;
  aez_neighbor_no: number | null;
  aez_checked_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LandInput {
  name: string;
  latitude: number;
  longitude: number;
  area_decimal: number;
  land_type?: LandType | null;
  soil_type_id?: string | null;
  percolation_mm_day?: number | null;
  bund_height_mm?: number | null;
  elevation_m?: number | null;
}

export interface AezLookup {
  status: string;
  aez_no: number | null;
  aez_name?: string | null;
  message?: string;
  neighbor?: string;
  neighbor_km?: number;
  nearest_aez?: number;
  nearest_aez_name?: string;
  nearest_aez_km?: number;
  distance_to_polygon_edge_km?: number;
  map_class_name?: string;
}

export interface SoilType {
  soil_type_id: string;
  display_name: string;
  drainable_porosity: number;
  percolation_min_mm_day: number | null;
  percolation_typical_mm_day: number | null;
  percolation_max_mm_day: number | null;
  percolation_status: string | null;
  percolation_note: string | null;
  source: string | null;
  verified: boolean;
}

export interface PercolationEvidence {
  evidence_id: string;
  soil_type_id: string;
  low_mm_day: number | null;
  typical_mm_day: number | null;
  high_mm_day: number | null;
  method: string | null;
  crop_season: string | null;
  location: string | null;
  soil_texture_reported: string | null;
  in_bangladesh: boolean | null;
  citation: string | null;
  url: string | null;
  status: string | null;
  note: string | null;
}

export interface VarietyRow {
  variety_id: string;
  variety_name: string;
  variety_name_bn: string | null;
  season: Season | null;
  maturity_days: number | null;
  yield_t_ha: number | null;
  plant_height_cm: number | null;
}

export interface CropCycle {
  id: string;
  land_id: string;
  variety_id: string | null;
  season: Season;
  establishment: "transplanted" | "direct_seeded";
  sowing_date: string | null;
  transplanting_date: string | null;
  expected_harvest_date: string | null;
  harvested_on: string | null;
  yield_goal_t_ha: number | null;
  status: "planned" | "active" | "harvested" | "abandoned";
  notes: string | null;
  created_at: string;
}

export interface CycleInput {
  variety_id?: string | null;
  season: Season;
  establishment?: "transplanted" | "direct_seeded";
  sowing_date?: string | null;
  transplanting_date?: string | null;
  expected_harvest_date?: string | null;
  yield_goal_t_ha?: number | null;
  status?: "planned" | "active";
  notes?: string | null;
}

export interface IrrigationLog {
  id: string;
  land_id: string;
  crop_cycle_id: string | null;
  irrigated_on: string;
  amount_mm: number;
  method: "AWD" | "continuous_flooding" | "other";
  tube_level_before_mm: number | null;
  source: "farmer" | "advice_followed";
  notes: string | null;
  created_at: string;
}

export interface IrrigationLogInput {
  irrigated_on: string;
  amount_mm: number;
  method?: IrrigationLog["method"];
  tube_level_before_mm?: number | null;
  source?: IrrigationLog["source"];
  notes?: string | null;
}

export interface FertilizerLog {
  id: string;
  land_id: string;
  crop_cycle_id: string | null;
  applied_on: string;
  material_kind: "chemical" | "organic";
  material_name: string;
  amount_kg: number;
  purpose: string | null;
  n_kg: number | null;
  p_kg: number | null;
  k_kg: number | null;
  s_kg: number | null;
  zn_kg: number | null;
  nutrient_basis: string | null;
  notes: string | null;
  created_at: string;
}

export interface FertilizerLogInput {
  applied_on: string;
  material_kind?: "chemical" | "organic";
  material_name: string;
  amount_kg: number;
  purpose?: string | null;
  notes?: string | null;
  n_kg?: number | null;
  p_kg?: number | null;
  k_kg?: number | null;
  s_kg?: number | null;
  zn_kg?: number | null;
}

export interface WaterState {
  land_id: string;
  state_date: string;
  s_mm: number;
  z_obs_mm: number | null;
  source: "initial" | "engine" | "farmer_observation";
}

export interface WaterObservationResult {
  date: string;
  z_obs_mm: number;
  s_mm: number;
  drainable_porosity: number;
}

export interface ReplayDay {
  date: string;
  et0: number;
  kc: number;
  stage: string;
  etc: number;
  rain: number;
  effective_rain: number;
  s_provisional: number;
  irrigation_mm: number;
  s_end: number;
  state_source: string;
}

export interface IrrigationAdvice {
  land_id: string;
  date: string;
  variety_id: string;
  stage: string;
  day_of_stage_clock: number;
  et0_mm: number;
  kc: number;
  etc_mm: number;
  percolation_mm: number | null;
  percolation: {
    basis: string;
    scenario: PercolationScenario | null;
    soil_status?: string | null;
    soil_note?: string | null;
    evidence?: Array<Record<string, unknown>>;
  };
  rain_mm: number;
  effective_rain_mm: number;
  s_start_mm: number;
  s_provisional_mm: number;
  s_trigger_mm: number;
  z_trigger_mm: number | null;
  trigger_hit: boolean;
  irrigate: boolean;
  irrigation_mm: number;
  expected_tube_level_after_mm: number;
  protocol: { id: string; verified: boolean; source: string };
  soil: { id: string; drainable_porosity: number; verified: boolean | null };
  replayed_days: ReplayDay[];
  warnings: string[];
  assumptions: string[];
  engine_version: string;
}

export interface SoilTestInput {
  N?: number | null;
  P?: number | null;
  K?: number | null;
  S?: number | null;
  Zn?: number | null;
}

export interface NutrientDose {
  nutrient: string;
  soil_class: string | null;
  min_kg_ha: number | null;
  max_kg_ha: number | null;
  as_printed: string | null;
  page: string | null;
  note: string | null;
  product: string | null;
  product_min_kg_ha: number | null;
  product_max_kg_ha: number | null;
  product_factor: number | null;
  for_land_nutrient_kg_min?: number | null;
  for_land_nutrient_kg_max?: number | null;
  for_land_product_kg_min?: number | null;
  for_land_product_kg_max?: number | null;
  // what is left of the season dose after the nutrients logged for this crop
  applied_tracked?: boolean;
  applied_kg_ha?: number;
  still_needed_kg_ha_min?: number | null;
  still_needed_kg_ha_max?: number | null;
  enough_applied?: boolean;
  for_land_still_needed_product_kg_min?: number | null;
  for_land_still_needed_product_kg_max?: number | null;
}

export interface FertilizerOption {
  method: "soil_test" | "zone_pattern";
  table_id: string | null;
  season: string;
  yield_goal_t_ha: number | null;
  doses: NutrientDose[];
  organic_t_ha_as_printed: string | null;
  warnings: string[];
  pages: string[];
  /** Ch.8 cropping patterns this dose is printed for (zone patterns only; absent in older saved advice). */
  patterns?: string[];
}

export interface FertilizerAdvice {
  land_id: string;
  aez_no: number | null;
  aez_status: string | null;
  season: Season;
  method: "soil_test" | "zone_pattern";
  area_decimal: number;
  applied_so_far_kg_ha: Record<string, number>;
  options: FertilizerOption[];
  engine_version: string;
  source: string;
}

export interface VarietyCandidate {
  variety_id: string;
  name: string;
  name_bn: string | null;
  yield_t_ha: number | null;
  maturity_days: number | null;
  window_status: string;
  seedling_age: string | null;
  transplanting_window: string | null;
  frg_dose_tier: string | null;
  reasons: string[];
  source_url: string | null;
}

export interface VarietyAdvice {
  land_id: string;
  season: Season;
  date: string;
  land_type: LandType | null;
  aez_no: number | null;
  needs: StressNeed[];
  max_duration_days: number | null;
  candidates: number;
  recommended: VarietyCandidate[];
  excluded_counts: Record<string, number>;
  notes: string[];
  engine_version: string;
  source: string;
}

export interface AdviceRecord {
  id: string;
  kind: "fertilizer" | "irrigation" | "variety";
  engine_version: string;
  input: Record<string, unknown>;
  output: Record<string, unknown>;
  created_at: string;
}

export interface ChatSession {
  id: string;
  user_id: string;
  land_id: string | null;
  title: string | null;
  created_at: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls: Array<{ name: string; args: Record<string, unknown> }> | null;
  created_at: string;
}

export interface ChatReply {
  session_id: string;
  reply: string;
  tools_used: Array<{ tool: string; args: Record<string, unknown> }>;
}

export interface Health {
  status: string;
  version: string;
}

export type CalendarNote = "light_soil_k" | "baman_max_tillering" | "partial_soil_test" | "short_duration" | "see_fertilizer_tab" | "other_nutrients";

export interface CalendarEvent {
  key: "basal" | "urea_2" | "urea_3" | "stop_irrigation" | "harvest";
  date_from: string | null;
  date_to: string | null;
  estimated: boolean;
  source_page: string | null;
  products: { product: string; kg_min: number; kg_max: number }[];
  notes: CalendarNote[];
}

export interface CropCalendar {
  land_id: string;
  on: string;
  cycle: { id: string; season: Season; establishment: CropCycle["establishment"]; variety_name: string | null; variety_name_bn: string | null } | null;
  crop_day: number | null;
  events: CalendarEvent[];
  notes: CalendarNote[];
}

export type FieldState = "water" | "bare" | "dense" | "growing" | "falling" | "some";

export type FieldRisk = "flood" | "waterlogging" | "decline";

export interface SatellitePoint {
  risks: FieldRisk[];
  state: FieldState;
  date: string;
  ndvi: number;
  ndwi: number;
  image: string;
  ndvi_image: string;
}

export interface SatelliteObservation {
  land_id: string;
  side_m: number;
  context_m: number;
  status: "ok" | "old" | "no_data";
  behind: boolean | null;
  neighbour_ndvi: number | null;
  inspect: boolean | null;
  risks: FieldRisk[];
  points: SatellitePoint[];
  periods: { state: FieldState; from: string; to: string }[];
}

export type DiseaseKey = "blast" | "brown_spot" | "bacterial_blight" | "sheath_blight" | "tungro" | "healthy" | "unsure";

export type SpotLevel = "g" | "y" | "r";
export type LeafSign = "spot" | "burn" | "yellow" | "bug";

export interface DiseaseReport {
  id: string;
  parent_id: string | null;
  disease: DiseaseKey;
  confidence: "high" | "medium" | "low";
  seen: string;
  change: "better" | "same" | "worse" | "unclear" | null;
  action: "follow_up" | "see_officer" | "none";
  follow_up_on: string | null;
  image: string | null;
  created_at: string;
  spots: SpotLevel[] | null;
  sign: LeafSign | null;
  spread: "none" | "one" | "some" | "most" | null;
  advice: { bn: string[]; en: string[]; page: string; url: string } | null;
}

export interface DiseaseFollowUp {
  report_id: string;
  land_id: string;
  land_name: string;
  disease: DiseaseKey;
  follow_up_on: string;
}

// ---- farm money records -----------------------------------------------------------------------------------
export type FarmKind = "expense" | "income" | "harvest";
export type FarmCategory = "seed" | "fertilizer" | "pesticide" | "irrigation" | "labor" | "land_prep" | "transport" | "other";

export interface FarmRow {
  kind: FarmKind;
  category: FarmCategory | null;
  item: string;
  entry_date: string | null;
  qty_kg: number | null;
  amount_bdt: number | null;
}

export interface FarmEntry extends FarmRow {
  id: string;
  season: Season;
  year: number;
  source: "manual" | "memo";
}

export interface FarmSeason {
  season: Season;
  year: number;
  cost: number | null;
  by_category: Partial<Record<FarmCategory, number>>;
  harvest_kg: number | null;
  revenue: number | null;
  profit: number | null;
  cost_per_kg: number | null;
  cost_per_decimal: number | null;
}

export interface ShapEffect {
  factor: "usual" | "season" | "area" | "history_count" | "spending_level" | "own_trend" | "month" | "ahead";
  pct: number;
}

export interface FarmForecast {
  why: { start: number; start_is_own: boolean; effects: ShapEffect[] };
  season: Season;
  year: number;
  total: { low: number; expected: number; high: number };
  by_category: Record<FarmCategory, number>;
  own_average: number | null;
  seasons_used: number;
  confidence: "medium" | "low";
  synthetic: boolean;
}

// ---- selling paddy -----------------------------------------------------------------------------------------
export interface RicePrices {
  until: string; // YYYY-MM
  history: { month: string; taka_per_kg: number }[];
}

export interface SellAdvice {
  why: ShapEffect[] | null;
  months: number;
  needed: number;
  later: { low: number; expected: number; high: number } | null;
  verdict: "sell" | "keep" | "unsure" | "no_model";
  cost_per_maund: number | null;
  margin_now: number | null;
}

// ---- home screen weather -----------------------------------------------------------------------------------
export type WeatherWarning = "storm" | "heavy_rain" | "strong_wind" | "heat" | "cold";

export interface WeatherOutlook {
  now: { temperature: number; humidity: number; rain_mm: number; wind_kmh: number; code: number };
  days: { date: string; code: number; t_max: number; t_min: number; rain_mm: number; rain_chance: number; gust_kmh: number; warnings: WeatherWarning[] }[];
}
