import { apiFetch } from '@/services/http'
import { throwHttpError } from '@/services/trafficAnalysis'
import type { FeatureCollection } from 'geojson'

// Relative in dev too: vite proxies /api to this checkout's own backend, whose
// port changes per git worktree (wtx writes the ports in .env.worktree).
const API_BASE_URL = '/api/v1/cvrp'

export interface CVRPRequest {
  waste_type: string
  n_vehicles: number
  vehicle_capacity: number
  max_runtime: number
  waste_per_centroid: number
  load_unit: string
  edge_modifications: Array<{ u: number; v: number; action: string; speed_kph?: number }>
}

export interface CVRPRouteSegment {
  route_id: number
  trip_id: number
  path_coordinates: [number, number][]
  load_kg: number
}

export interface CVRPEdgeLoad {
  u: number
  v: number
  load: number
}

export interface CVRPSolveResponse {
  n_routes: number
  n_missing_clients: number
  total_distance_m: number
  route_segments: CVRPRouteSegment[]
  edge_loads: CVRPEdgeLoad[]
  load_unit: string
  solve_time_ms: number
  centroids_used: number
}

export async function solveCVRP(req: CVRPRequest): Promise<CVRPSolveResponse> {
  const response = await apiFetch(`${API_BASE_URL}/solve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req)
  })
  if (!response.ok) await throwHttpError(response, 'Failed to solve')
  return response.json()
}

export async function fetchCVRPCentroids(wasteType: string): Promise<FeatureCollection> {
  const response = await apiFetch(`${API_BASE_URL}/centroids?waste_type=${wasteType}`)
  if (!response.ok) await throwHttpError(response, `Failed to fetch centroids for ${wasteType}`)
  return response.json()
}
