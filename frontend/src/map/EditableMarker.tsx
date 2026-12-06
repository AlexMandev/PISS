import { Marker, Popup } from 'maplibre-gl';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useMap } from './MapView';

interface EditableMarkerProps {
  lon: number;
  lat: number;
  variant: 'hub' | 'locker';
  label: string;
  draggable: boolean;
  onMove: (lon: number, lat: number) => void;
  popup: ReactNode;
}

export function EditableMarker({ lon, lat, variant, label, draggable, onMove, popup }: EditableMarkerProps) {
  const map = useMap();
  const [element] = useState(() => document.createElement('div'));
  const [popupContainer] = useState(() => document.createElement('div'));
  const markerRef = useRef<Marker | null>(null);
  const onMoveRef = useRef(onMove);
  const initial = useRef({ lon, lat, draggable });

  useEffect(() => {
    onMoveRef.current = onMove;
  });

  useEffect(() => {
    const { lon: startLon, lat: startLat, draggable: startDraggable } = initial.current;
    const marker = new Marker({ element, draggable: startDraggable })
      .setLngLat([startLon, startLat])
      .setPopup(new Popup({ offset: 16, maxWidth: '280px', focusAfterOpen: false }).setDOMContent(popupContainer))
      .addTo(map);
    marker.on('dragend', () => {
      const position = marker.getLngLat();
      onMoveRef.current(position.lng, position.lat);
    });
    markerRef.current = marker;
    return () => {
      marker.remove();
      markerRef.current = null;
    };
  }, [map, element, popupContainer]);

  useEffect(() => {
    markerRef.current?.setLngLat([lon, lat]);
  }, [lon, lat]);

  useEffect(() => {
    markerRef.current?.setDraggable(draggable);
  }, [draggable]);

  useEffect(() => {
    const classes = ['pin', `pin--${variant}`];
    element.classList.add(...classes);
    return () => element.classList.remove(...classes);
  }, [element, variant]);

  return (
    <>
      {createPortal(<span className="pin__label">{label}</span>, element)}
      {createPortal(popup, popupContainer)}
    </>
  );
}
