/** Typed wrappers over the two api calls. One function per backend endpoint, nothing else talks to the network. */
import { private_api_call, public_api_call } from "./api";
import type * as T from "./types";

const q = encodeURIComponent;

// ---- auth -------------------------------------------------------------------------------------------------
export const register = (b: { phone: string; full_name: string; password: string; language: T.Lang }) =>
  public_api_call<T.AuthResult>("/auth/register", { method: "POST", body: b });
export const login = (b: { phone: string; password: string }) => public_api_call<T.AuthResult>("/auth/login", { method: "POST", body: b });
export const me = () => private_api_call<T.User>("/auth/me");
export const health = () => public_api_call<T.Health>("/health");

// ---- reference --------------------------------------------------------------------------------------------
export const lookupAez = (lat: number, lon: number) => public_api_call<T.AezLookup>("/reference/aez", { query: { lat, lon } });
export const listVarieties = (season?: T.Season) => public_api_call<T.VarietyRow[]>("/reference/varieties", { query: { season } });
export const listSoilTypes = () => public_api_call<T.SoilType[]>("/reference/soil-types");
export const listPercolationEvidence = (soil_type_id?: string) =>
  public_api_call<T.PercolationEvidence[]>("/reference/percolation-evidence", { query: { soil_type_id } });

// ---- lands ------------------------------------------------------------------------------------------------
export const listLands = () => private_api_call<T.Land[]>("/lands");
export const getLand = (id: string) => private_api_call<T.Land>(`/lands/${q(id)}`);
export const createLand = (b: T.LandInput) => private_api_call<T.Land>("/lands", { method: "POST", body: b });
export const updateLand = (id: string, b: Partial<T.LandInput>) => private_api_call<T.Land>(`/lands/${q(id)}`, { method: "PATCH", body: b });
export const deleteLand = (id: string) => private_api_call<void>(`/lands/${q(id)}`, { method: "DELETE" });

// ---- crop cycles ------------------------------------------------------------------------------------------
export const listCycles = (landId: string) => private_api_call<T.CropCycle[]>(`/lands/${q(landId)}/cycles`);
export const createCycle = (landId: string, b: T.CycleInput) =>
  private_api_call<T.CropCycle>(`/lands/${q(landId)}/cycles`, { method: "POST", body: b });
export const harvestCycle = (landId: string, cycleId: string, b: { harvested_on: string; status?: "harvested" | "abandoned" }) =>
  private_api_call<T.CropCycle>(`/lands/${q(landId)}/cycles/${q(cycleId)}/harvest`, { method: "POST", body: b });

export const cropCalendar = (landId: string, on: string) =>
  private_api_call<T.CropCalendar>(`/lands/${q(landId)}/calendar`, { query: { on } });

// ---- irrigation history -----------------------------------------------------------------------------------
export const listIrrigationLogs = (landId: string, since?: string) =>
  private_api_call<T.IrrigationLog[]>(`/lands/${q(landId)}/irrigation-logs`, { query: { since } });
export const addIrrigationLog = (landId: string, b: T.IrrigationLogInput) =>
  private_api_call<T.IrrigationLog>(`/lands/${q(landId)}/irrigation-logs`, { method: "POST", body: b });
export const deleteIrrigationLog = (landId: string, logId: string) =>
  private_api_call<void>(`/lands/${q(landId)}/irrigation-logs/${q(logId)}`, { method: "DELETE" });
export const addWaterObservation = (landId: string, b: { observed_on: string; z_obs_mm: number }) =>
  private_api_call<T.WaterObservationResult>(`/lands/${q(landId)}/water-observations`, { method: "POST", body: b });
export const listWaterState = (landId: string, limit = 60) =>
  private_api_call<T.WaterState[]>(`/lands/${q(landId)}/water-state`, { query: { limit } });

// ---- fertilizer history -----------------------------------------------------------------------------------
export const listFertilizerLogs = (landId: string) => private_api_call<T.FertilizerLog[]>(`/lands/${q(landId)}/fertilizer-logs`);
export const addFertilizerLog = (landId: string, b: T.FertilizerLogInput) =>
  private_api_call<T.FertilizerLog>(`/lands/${q(landId)}/fertilizer-logs`, { method: "POST", body: b });
export const deleteFertilizerLog = (landId: string, logId: string) =>
  private_api_call<void>(`/lands/${q(landId)}/fertilizer-logs/${q(logId)}`, { method: "DELETE" });

// ---- advice -----------------------------------------------------------------------------------------------
export const irrigationAdvice = (landId: string, b: { on?: string; flowering?: boolean; percolation_scenario?: T.PercolationScenario }) =>
  private_api_call<T.IrrigationAdvice>(`/lands/${q(landId)}/advice/irrigation`, { method: "POST", body: b });
export const fertilizerAdvice = (
  landId: string,
  b: { season: T.Season; yield_goal_t_ha?: number | null; soil_test?: T.SoilTestInput | null; aman_type?: "T.Aman" | "B.Aman" },
) => private_api_call<T.FertilizerAdvice>(`/lands/${q(landId)}/advice/fertilizer`, { method: "POST", body: b });
export const varietyAdvice = (
  landId: string,
  b: { season: T.Season; on?: string; needs?: T.StressNeed[]; max_duration_days?: number | null; limit?: number },
) => private_api_call<T.VarietyAdvice>(`/lands/${q(landId)}/advice/variety`, { method: "POST", body: b });
export const adviceHistory = (landId: string, kind?: T.AdviceRecord["kind"], limit = 20) =>
  private_api_call<T.AdviceRecord[]>(`/lands/${q(landId)}/advice`, { query: { kind, limit } });

// ---- chat -------------------------------------------------------------------------------------------------
export const chatSend = (b: { message: string; session_id?: string | null; land_id?: string | null }) =>
  private_api_call<T.ChatReply>("/chat", { method: "POST", body: b });
export const satellite = (landId: string) => private_api_call<T.SatelliteObservation>(`/lands/${q(landId)}/satellite`);
export const diseaseReports = (landId: string) => private_api_call<T.DiseaseReport[]>(`/lands/${q(landId)}/disease`);
export const diagnose = (landId: string, b: { spots: T.SpotLevel[]; sign: T.LeafSign | null; image: string | null; parent_id: string | null }) =>
  private_api_call<T.DiseaseReport>(`/lands/${q(landId)}/disease`, { method: "POST", body: b });
export const diseaseFollowUps = () => private_api_call<T.DiseaseFollowUp[]>("/disease/follow-ups");
export const chatSpeech = (text: string) => private_api_call<Blob>("/chat/speech", { method: "POST", body: { text }, blob: true });
export const listChatSessions = () => private_api_call<T.ChatSession[]>("/chat/sessions");
export const listChatMessages = (sessionId: string) => private_api_call<T.ChatMessage[]>(`/chat/sessions/${q(sessionId)}/messages`);

// ---- farm money records -----------------------------------------------------------------------------------
export const farmRecords = (landId: string) => private_api_call<{ entries: T.FarmEntry[]; seasons: T.FarmSeason[] }>(`/lands/${q(landId)}/farm`);
export const addFarmEntries = (landId: string, b: { season: T.Season; year: number; source: "manual" | "memo"; entries: T.FarmRow[] }) =>
  private_api_call<T.FarmEntry[]>(`/lands/${q(landId)}/farm/entries`, { method: "POST", body: b });
export const deleteFarmEntry = (landId: string, id: string) => private_api_call<void>(`/lands/${q(landId)}/farm/entries/${q(id)}`, { method: "DELETE" });
export const readMemo = (landId: string, b: { year: number; text: string; file: string | null; mime: string | null }) =>
  private_api_call<{ rows: (T.FarmRow & { uncertain: boolean })[] }>(`/lands/${q(landId)}/farm/extract`, { method: "POST", body: b });
export const farmForecast = (landId: string, season: T.Season, year: number) =>
  private_api_call<T.FarmForecast>(`/lands/${q(landId)}/farm/forecast`, { query: { season, year } });

// ---- selling paddy -----------------------------------------------------------------------------------------
export const ricePrices = () => private_api_call<T.RicePrices>("/market/rice");
export const sellOrKeep = (landId: string, query: { price: number; months: number; storage: number; loss: number; interest: number }) =>
  private_api_call<T.SellAdvice>(`/lands/${q(landId)}/farm/sell`, { query });

export const landWeather = (landId: string) => private_api_call<T.WeatherOutlook>(`/lands/${q(landId)}/weather`);
