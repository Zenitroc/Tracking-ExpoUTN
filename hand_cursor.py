"""Mueve el cursor real con la punta del indice, sin generar clicks."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import cv2
import mediapipe as mp
import pyautogui


# Configuracion principal ----------------------------------------------------
SMOOTHING = 0.22          # 0 < valor <= 1; menor = mas suave y mas lento
LOCK_DELAY_MS = 500
LOST_TIMEOUT_MS = 1200
ACTIVE_ZONE_MARGIN = 0.15 # margen de cada borde como proporcion de la imagen
CAMERA_INDEX = 0
MIRROR_CAMERA = True
MOVE_MOUSE_ENABLED = True

MAX_HANDS = 2
MIN_DETECTION_CONFIDENCE = 0.65
MIN_TRACKING_CONFIDENCE = 0.60


@dataclass
class HandObservation:
    index_x: float
    index_y: float
    wrist_x: float
    wrist_y: float
    landmarks: object


def inside_active_zone(x: float, y: float) -> bool:
    m = ACTIVE_ZONE_MARGIN
    return m <= x <= 1.0 - m and m <= y <= 1.0 - m


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def map_to_screen(value: float, size: int) -> float:
    """Mapea un eje de la zona activa al eje completo de la pantalla."""
    normalized = (value - ACTIVE_ZONE_MARGIN) / (1.0 - 2.0 * ACTIVE_ZONE_MARGIN)
    return max(0.0, min(float(size - 1), normalized * (size - 1)))


def main() -> None:
    if not 0.0 < SMOOTHING <= 1.0:
        raise ValueError("SMOOTHING debe estar entre 0 (exclusivo) y 1")
    if not 0.0 <= ACTIVE_ZONE_MARGIN < 0.5:
        raise ValueError("ACTIVE_ZONE_MARGIN debe estar entre 0 y 0.5")

    camera = cv2.VideoCapture(CAMERA_INDEX)
    if not camera.isOpened():
        raise RuntimeError(f"No se pudo abrir CAMERA_INDEX={CAMERA_INDEX}")

    screen_width, screen_height = pyautogui.size()
    pyautogui.FAILSAFE = False  # el mapeo puede alcanzar las esquinas
    pyautogui.PAUSE = 0

    hands_api = mp.solutions.hands
    drawer = mp.solutions.drawing_utils
    candidate_since: float | None = None
    candidate_wrist: tuple[float, float] | None = None
    active = False
    last_seen: float | None = None
    active_wrist: tuple[float, float] | None = None
    smooth_cursor: tuple[float, float] | None = None
    paused = False
    show_debug = True

    try:
        with hands_api.Hands(
            static_image_mode=False,
            max_num_hands=MAX_HANDS,
            min_detection_confidence=MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=MIN_TRACKING_CONFIDENCE,
        ) as detector:
            while True:
                ok, frame = camera.read()
                if not ok:
                    print("No se pudo leer un frame de la webcam.")
                    break
                if MIRROR_CAMERA:
                    frame = cv2.flip(frame, 1)

                now = time.monotonic()
                result = detector.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                observations: list[HandObservation] = []
                for hand in result.multi_hand_landmarks or []:
                    tip = hand.landmark[hands_api.HandLandmark.INDEX_FINGER_TIP]
                    wrist = hand.landmark[hands_api.HandLandmark.WRIST]
                    observations.append(
                        HandObservation(tip.x, tip.y, wrist.x, wrist.y, hand)
                    )

                selected: HandObservation | None = None
                if active:
                    # Aproxima la identidad mediante cercania con la ultima muneca.
                    if observations:
                        selected = min(
                            observations,
                            key=lambda hand: distance(
                                (hand.wrist_x, hand.wrist_y),
                                active_wrist or (hand.wrist_x, hand.wrist_y),
                            ),
                        )
                        active_wrist = (selected.wrist_x, selected.wrist_y)
                        last_seen = now
                    elif last_seen is not None and (now - last_seen) * 1000 >= LOST_TIMEOUT_MS:
                        active = False
                        active_wrist = None
                        smooth_cursor = None
                        candidate_since = None
                        candidate_wrist = None
                else:
                    valid = [h for h in observations if inside_active_zone(h.index_x, h.index_y)]
                    candidate = min(
                        valid,
                        key=lambda h: distance((h.index_x, h.index_y), (0.5, 0.5)),
                        default=None,
                    )
                    if candidate is None:
                        candidate_since = None
                        candidate_wrist = None
                    else:
                        wrist = (candidate.wrist_x, candidate.wrist_y)
                        # Una mano candidata distinta debe cumplir otra vez la demora.
                        if candidate_wrist is None or distance(wrist, candidate_wrist) > 0.22:
                            candidate_since = now
                        candidate_wrist = wrist
                        if candidate_since is not None and (now - candidate_since) * 1000 >= LOCK_DELAY_MS:
                            active = True
                            selected = candidate
                            active_wrist = wrist
                            last_seen = now
                            candidate_since = None
                            candidate_wrist = None

                # Perder la mano o salir de la zona detiene el mouse de inmediato,
                # aunque el bloqueo se conserve durante LOST_TIMEOUT_MS.
                can_move = (
                    active and selected is not None
                    and inside_active_zone(selected.index_x, selected.index_y)
                    and not paused and MOVE_MOUSE_ENABLED
                )
                if can_move and selected is not None:
                    target = (
                        map_to_screen(selected.index_x, screen_width),
                        map_to_screen(selected.index_y, screen_height),
                    )
                    if smooth_cursor is None:
                        smooth_cursor = target
                    else:
                        smooth_cursor = tuple(
                            old + (new - old) * SMOOTHING
                            for old, new in zip(smooth_cursor, target)
                        )
                    pyautogui.moveTo(*smooth_cursor, duration=0)

                height, width = frame.shape[:2]
                if show_debug:
                    mx, my = int(width * ACTIVE_ZONE_MARGIN), int(height * ACTIVE_ZONE_MARGIN)
                    cv2.rectangle(frame, (mx, my), (width - mx, height - my), (0, 220, 255), 2)
                    for hand in observations:
                        drawer.draw_landmarks(frame, hand.landmarks, hands_api.HAND_CONNECTIONS)
                    if selected is not None:
                        point = (int(selected.index_x * width), int(selected.index_y * height))
                        cv2.circle(frame, point, 12, (0, 255, 0), -1)

                    if paused:
                        state, color = "PAUSADO", (0, 165, 255)
                    elif active and selected is not None:
                        state, color = "ACTIVO", (0, 255, 0)
                    elif active:
                        state, color = "MANO PERDIDA (esperando)", (0, 165, 255)
                    elif candidate_since is not None:
                        elapsed = min(LOCK_DELAY_MS, int((now - candidate_since) * 1000))
                        state, color = f"BLOQUEANDO {elapsed}/{LOCK_DELAY_MS} ms", (255, 200, 0)
                    else:
                        state, color = "SIN USUARIO", (0, 0, 255)
                    cv2.putText(frame, state, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.75, color, 2, cv2.LINE_AA)
                    cv2.putText(frame, "q: salir | p: pausa | d: overlays", (20, height - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

                cv2.imshow("Hand Cursor - Debug", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("p"):
                    paused = not paused
                    smooth_cursor = None
                if key == ord("d"):
                    # La imagen queda abierta para que OpenCV siga recibiendo q/p/d.
                    show_debug = not show_debug
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
