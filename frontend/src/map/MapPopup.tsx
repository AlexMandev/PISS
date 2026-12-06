import { Popup, type LngLatLike } from 'maplibre-gl';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useMap } from './MapView';

interface MapPopupProps {
  lngLat: LngLatLike;
  onClose: () => void;
  children: ReactNode;
}

export function MapPopup({ lngLat, onClose, children }: MapPopupProps) {
  const map = useMap();
  const [container] = useState(() => document.createElement('div'));
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  });

  useEffect(() => {
    const popup = new Popup({ maxWidth: '320px', focusAfterOpen: false })
      .setLngLat(lngLat)
      .setDOMContent(container)
      .addTo(map);
    const handleClose = () => onCloseRef.current();
    popup.on('close', handleClose);
    return () => {
      popup.off('close', handleClose);
      popup.remove();
    };
  }, [map, container, lngLat]);

  return createPortal(children, container);
}
