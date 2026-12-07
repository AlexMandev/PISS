import type { Feature, FeatureCollection, Point } from 'geojson';
import { useEffect, useRef, useState } from 'react';
import type { DroneTelemetry } from '../../api/sensorthings';

export interface DroneFeatureProps {
  id: string;
  code: string;
  state: string | null;
  battery: number | null;
  hub_code: string | null;
  observed_at: string | null;
}

export type DroneCollection = FeatureCollection<Point, DroneFeatureProps>;
type Position = [number, number];

const FRAME_MS = 100;
// Larger jumps (e.g. a drone reset to its hub) are shown immediately instead of sliding across the city.
const MAX_ANIMATED_JUMP_DEG = 0.05;
const EMPTY: DroneCollection = { type: 'FeatureCollection', features: [] };

const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

function toFeature(drone: DroneTelemetry, position: Position): Feature<Point, DroneFeatureProps> {
  return {
    type: 'Feature',
    id: drone.id,
    geometry: { type: 'Point', coordinates: position },
    properties: {
      id: drone.id,
      code: drone.code,
      state: drone.state,
      battery: drone.battery,
      hub_code: drone.hubCode,
      observed_at: drone.observedAt,
    },
  };
}

function interpolate(from: Position | undefined, drone: DroneTelemetry, progress: number): Position {
  const target: Position = [drone.lon, drone.lat];
  if (!from) return target;
  const far = Math.abs(from[0] - target[0]) > MAX_ANIMATED_JUMP_DEG || Math.abs(from[1] - target[1]) > MAX_ANIMATED_JUMP_DEG;
  if (far) return target;
  return [from[0] + (target[0] - from[0]) * progress, from[1] + (target[1] - from[1]) * progress];
}

export function useAnimatedDrones(drones: DroneTelemetry[] | undefined, durationMs: number): DroneCollection {
  const [collection, setCollection] = useState<DroneCollection>(EMPTY);
  const shown = useRef(new Map<string, Position>());

  useEffect(() => {
    if (!drones) return;
    const origins = new Map(shown.current);
    const moving = drones.some((drone) => {
      const from = origins.get(drone.id);
      return from !== undefined && (from[0] !== drone.lon || from[1] !== drone.lat);
    });
    const animate = moving && !prefersReducedMotion();
    const start = performance.now();
    let frame = 0;
    let lastPaint = -Infinity;

    const paint = (progress: number) => {
      const next = new Map<string, Position>();
      const features = drones.map((drone) => {
        const position = interpolate(origins.get(drone.id), drone, progress);
        next.set(drone.id, position);
        return toFeature(drone, position);
      });
      shown.current = next;
      setCollection({ type: 'FeatureCollection', features });
    };

    if (!animate) {
      paint(1);
      return;
    }
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / durationMs);
      if (progress === 1 || now - lastPaint >= FRAME_MS) {
        lastPaint = now;
        paint(progress);
      }
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [drones, durationMs]);

  return collection;
}
