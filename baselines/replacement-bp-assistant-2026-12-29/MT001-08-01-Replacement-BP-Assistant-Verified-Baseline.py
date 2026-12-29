"""Standalone Python recreation of guided-breathing-pacer-v6.html.
Install: python -m pip install PySide6
Run:     python guided_breathing_pacer_v6.py
"""
import math
import sys
import time
import wave
import struct
import tempfile
import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QUrl, QProcess
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QFont, QRadialGradient, QPainterPath, QShortcut, QKeySequence
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QCheckBox, QFrame
from PySide6.QtMultimedia import QSoundEffect, QMediaPlayer, QAudioOutput

SESSION = 300.0
MODES = {
    '5-5': [('Inhale', 5, .72, 1.15), ('Exhale', 5, 1.15, .72)],
    '4-4-4-4': [('Inhale', 4, .72, 1.15), ('Hold', 4, 1.15, 1.15), ('Exhale', 4, 1.15, .72), ('Hold', 4, .72, .72)],
    '4-7-8': [('Inhale', 4, .72, 1.15), ('Hold', 7, 1.15, 1.15), ('Exhale', 8, 1.15, .72)],
}
COLORS = {
    'Inhale': ('#a8c7fa', '#8ab4f8', '#5882b8', 528.00, 660.00),
    'Hold': ('#fde293', '#fdd663', '#9c8746', 440.00, 554.37),
    'Exhale': ('#81c995', '#6dd58c', '#498762', 349.23, 440.00),
}

class Audio:
    def __init__(self):
        self.folder = tempfile.TemporaryDirectory(prefix='breathing_pacer_')
        self.effects = {}
        # Generate small PCM WAV files locally; no audio downloads required.
        for name, values in COLORS.items():
            self._make(name + '_chime', values[3], 1.5, True)
            self._make(name + '_tick', values[4], .16, False)
        self._make('complete', 659.25, 1.5, True)

    def _make(self, key, freq, duration, chime):
        path = Path(self.folder.name) / (key + '.wav')
        rate = 22050
        count = int(rate * duration)
        with wave.open(str(path), 'wb') as wav:
            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(rate)
            samples = bytearray()
            for i in range(count):
                t = i / rate
                if chime:
                    envelope = min(1, t / .05) * math.exp(-5.1 * t / duration)
                    value = (math.sin(2 * math.pi * freq * t) + .22 * math.sin(4 * math.pi * freq * t)) * .14 * envelope
                else:
                    envelope = min(1, t / .015) * math.exp(-6 * t / duration)
                    value = math.sin(2 * math.pi * freq * t) * .025 * envelope
                samples.extend(struct.pack('<h', int(max(-1, min(1, value)) * 32767)))
            wav.writeframes(samples)
        effect = QSoundEffect()
        effect.setSource(QUrl.fromLocalFile(str(path)))
        effect.setVolume(.55 if chime else .7)
        self.effects[key] = effect

    def play(self, key):
        effect = self.effects[key]
        effect.stop()
        effect.play()

class PacerCanvas(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setMinimumHeight(360)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor('#eef4fd'))
        scale = min(self.width() / 760, self.height() / 400)
        p.translate((self.width() - 760 * scale) / 2, (self.height() - 400 * scale) / 2)
        p.scale(scale, scale)
        o = self.owner
        if o.sequence_active and o.stage_index in (8, 10):
            t = time.perf_counter() - o.stage_started
            shimmer = 0.5 + 0.5 * math.sin(t * 0.9)
            center = QPointF(380, 200)
            # Ambient recovery motion: a faint halo gently expands and fades.
            # It does not represent an inhale/exhale rhythm.
            halo_radius = 139 + 9 * shimmer
            halo = QColor('#83b7ee')
            halo.setAlpha(int(38 + 42 * (1 - shimmer)))
            p.setPen(QPen(halo, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(center, halo_radius, halo_radius)
            p.setPen(QPen(QColor('#83b7ee'), 4))
            p.drawEllipse(center, 150, 150)
            radius = 103 + 5 * shimmer
            gradient = QRadialGradient(center, radius)
            gradient.setColorAt(0, QColor('#b9d8ff'))
            gradient.setColorAt(1, QColor(240, 247, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(gradient))
            p.drawEllipse(center, radius, radius)
            p.setPen(QColor('#075bb8'))
            p.setFont(QFont('Segoe UI', 23, QFont.Weight.Bold))
            p.drawText(QRectF(245, 172, 270, 60), Qt.AlignmentFlag.AlignCenter, 'Breathe Normally')
            p.end()
            return
        if o.sequence_active and o.stage_index in (9, 11):
            p.setPen(QPen(QColor('#83b7ee'), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(380, 200), 150, 150)
            p.setPen(QColor('#075bb8'))
            p.setFont(QFont('Segoe UI', 21, QFont.Weight.Bold))
            label = 'First Measurement' if o.stage_index == 9 else 'Second Measurement'
            p.drawText(QRectF(220, 172, 320, 60), Qt.AlignmentFlag.AlignCenter, label)
            p.end()
            return
        phases = MODES[o.mode]
        cycle = sum(v[1] for v in phases)
        elapsed = o.elapsed
        finished = elapsed >= SESSION
        cycle_time = elapsed % cycle
        angle = 360 * cycle_time / cycle
        idx, in_phase = 0, 0.0
        accum = 0
        for i, phase in enumerate(phases):
            if cycle_time < accum + phase[1]:
                idx, in_phase = i, cycle_time - accum
                break
            accum += phase[1]
        phase = phases[idx]
        arc_color, ring_color, wave_color, _, _ = COLORS[phase[0]]
        if finished:
            arc_color, ring_color, wave_color, _, _ = COLORS['Inhale']
            angle = 359.99
        # Gentle side waves.
        p.setPen(QPen(QColor(wave_color), 2.5))
        shift = math.sin(elapsed * 1.6) * 8
        for start, sign in [(45, 1), (545, -1)]:
            path = QPainterPath(QPointF(start, 200))
            path.quadTo(start + 55, 186 + sign * shift, start + 110, 200)
            path.quadTo(start + 145, 214 - sign * shift, start + 170, 200)
            p.drawPath(path)
        # Segmented circular track, with 4-degree gaps.
        start = 0.0
        for name, dur, _, _ in phases:
            span = 360 * dur / cycle
            c = QColor(COLORS[name][0]); c.setAlpha(56)
            p.setPen(QPen(c, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(230, 50, 300, 300), int((90 - start - 2) * 16), int(-(span - 4) * 16))
            start += span
        p.setPen(QPen(QColor(arc_color), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if angle > .01:
            p.drawArc(QRectF(230, 50, 300, 300), 90 * 16, int(-angle * 16))
        rad = math.radians(angle - 90)
        dot = QPointF(380 + 150 * math.cos(rad), 200 + 150 * math.sin(rad))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(arc_color)); p.drawEllipse(dot, 5.5, 5.5)
        # Breathing ring uses sinusoidal ease-in/ease-out, as in the HTML.
        progress = min(1.0, in_phase / phase[1])
        eased = (1 - math.cos(math.pi * progress)) / 2
        radius = 96 * (phase[2] + (phase[3] - phase[2]) * eased)
        gradient = QRadialGradient(380, 200, radius)
        glow = QColor(ring_color); glow.setAlpha(85); gradient.setColorAt(0, glow)
        glow.setAlpha(30); gradient.setColorAt(.65, glow)
        glow.setAlpha(0); gradient.setColorAt(1, glow)
        p.setBrush(QBrush(gradient)); p.drawEllipse(QPointF(380, 200), radius, radius)
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(ring_color), 2))
        p.drawEllipse(QPointF(380, 200), radius, radius)
        # Text and second-by-second dots.
        ready = not o.running and elapsed == 0
        label = 'Complete' if finished else ('Ready' if ready else ('Paused' if not o.running else phase[0]))
        count = '✓' if finished else ('1' if ready else str(int(in_phase) + 1))
        p.setPen(QColor('#9aa0a6')); p.setFont(QFont('Segoe UI', 16, QFont.Weight.Medium))
        p.drawText(QRectF(280, 146, 200, 45), Qt.AlignmentFlag.AlignCenter, label)
        p.setPen(QColor('#f1f3f4')); p.setFont(QFont('Segoe UI', 38, QFont.Weight.Bold))
        p.drawText(QRectF(280, 184, 200, 55), Qt.AlignmentFlag.AlignCenter, count)
        total = phases[0][1] if ready or finished else phase[1]
        active = -1 if finished else (0 if ready else int(in_phase))
        for i in range(total):
            p.setBrush(QColor(arc_color if i == active else '#5f6368'))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(380 - (total - 1) * 9 + i * 18, 246), 4.2 if i == active else 3.2, 4.2 if i == active else 3.2)
        p.end()

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('MT001-06 | Fourteen-Stage Prompt Sequence Test')
        self.resize(780, 665)
        self.setMinimumWidth(540)
        self.mode = '5-5'; self.elapsed = 0.0; self.running = False
        self.last_tick = None; self.last_phase = None; self.last_second = None
        self.audio = Audio()
        self.stage_index = 0
        self.sequence_active = False
        self.stage_started = 0.0
        self.stage_generation = 0
        self.awaiting_speech = False
        self.speech_completed = False
        self.exercise_chosen = False
        self.stage_timer_active = False
        self.stage_paused = False
        self.paused_at = None
        # Development Piper only. Never write to the packaged application.
        self.piper_exe = Path(r'C:\Users\neilf\Documents\MeaTabular\bp_app\piper\piper.exe')
        self.piper_model = Path(r'C:\Users\neilf\Documents\MeaTabular\bp_app\piper\voices\en_GB-cori-high.onnx')
        self.speech_folder = tempfile.TemporaryDirectory(prefix='mt_piper_speech_')
        self.piper_process = None
        self.pending_speech = None
        self.pending_wav = None
        self.playback_generation = None
        self.speech_player = QMediaPlayer(self)
        self.speech_output = QAudioOutput(self)
        self.speech_player.setAudioOutput(self.speech_output)
        self.speech_player.mediaStatusChanged.connect(self.on_speech_media_status)
        self.speech_player.errorOccurred.connect(self.on_speech_error)
        self.setStyleSheet('''
            QWidget { background: #eef4fd; color: #0a285c; font-family: "Segoe UI", Arial; }
            QLabel#muted { color: #376eaf; }
            QPushButton { background: #dceaff; border: 1px solid #86b2e8; border-radius: 16px; padding: 10px; }
            QPushButton:hover { background: #bedcff; }
            QPushButton:checked { background: #a8c7fa; color: #0b192c; font-weight: bold; }
            QCheckBox { spacing: 10px; }
        ''')
        root = QVBoxLayout(self); root.setContentsMargins(18, 14, 18, 18); root.setSpacing(14)
        top = QHBoxLayout()
        top.addStretch()
        self.play_button = QPushButton('▶  Start')
        self.play_button.clicked.connect(self.toggle)
        top.addWidget(self.play_button)
        root.addLayout(top)
        self.prompt_title = QLabel('Step 01 / 14 | Ready')
        self.prompt_title.setStyleSheet('font-size: 17px; color: #0b5fc5; font-weight: bold;')
        root.addWidget(self.prompt_title)
        self.prompt_label = QLabel('Select Begin Guided Session to start prompts.')
        self.prompt_label.setWordWrap(True)
        self.prompt_label.setMinimumHeight(62)
        self.prompt_label.setStyleSheet('background: #e1edff; color: #08265a; border-radius: 10px; padding: 10px; font-size: 15px;')
        root.addWidget(self.prompt_label)
        self.begin_button = QPushButton('Begin Guided Session')
        self.begin_button.clicked.connect(self.begin_sequence)
        root.addWidget(self.begin_button)
        self.canvas = PacerCanvas(self); root.addWidget(self.canvas, 1)
        divider = QFrame(); divider.setFrameShape(QFrame.Shape.HLine); divider.setStyleSheet('color: #343a40'); root.addWidget(divider)
        metrics = QHBoxLayout()
        self.session = QLabel(); self.rate = QLabel(); self.cycles = QLabel()
        for heading, target in [('Session left', self.session), ('Breathing rate', self.rate), ('Cycles', self.cycles)]:
            col = QVBoxLayout()
            label = QLabel(heading); label.setObjectName('muted'); label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            target.setAlignment(Qt.AlignmentFlag.AlignCenter)
            target.setStyleSheet('font-size: 19px; font-weight: 600; color: #08265a;')
            col.addWidget(label); col.addWidget(target); metrics.addLayout(col, 1)
        root.addLayout(metrics)
        divider2 = QFrame(); divider2.setFrameShape(QFrame.Shape.HLine); divider2.setStyleSheet('color: #343a40'); root.addWidget(divider2)
        title = QLabel('Breathing cadence'); title.setObjectName('muted'); root.addWidget(title)
        choices = QHBoxLayout(); self.buttons = {}
        for key, label in [('5-5', '5–5 Pace'), ('4-4-4-4', '4–4–4–4 Box'), ('4-7-8', '4–7–8 Relax')]:
            btn = QPushButton(label); btn.setCheckable(True); btn.setChecked(key == self.mode)
            btn.clicked.connect(lambda checked=False, k=key: self.change_mode(k))
            choices.addWidget(btn); self.buttons[key] = btn
        root.addLayout(choices)
        bottom = QHBoxLayout()
        self.audio_toggle = QCheckBox('Audio chimes'); self.audio_toggle.setChecked(True)
        bottom.addWidget(self.audio_toggle); bottom.addStretch()
        reset = QPushButton('Reset'); reset.clicked.connect(self.reset); bottom.addWidget(reset)
        root.addLayout(bottom)
        self.timer = QTimer(self); self.timer.setInterval(16); self.timer.timeout.connect(self.advance)
        self.stage_timer = QTimer(self)
        self.stage_timer.setInterval(100)
        self.stage_timer.timeout.connect(self.stage_tick)
        self.refresh()

    # Prompt-sequence increment only: speech-completion events will be added later.
    # 3-second placeholder delays are NOT a simulation of the future speech engine.
    STAGES = [
        ('Ready', 'Select Begin Guided Session to start prompts.', None, 'ready'),
        ('Launch', 'Prompted BP assistance is opening.', 3, 'speech'),
        ('Welcome', 'Let’s take a moment to get comfortable.', 3, 'speech'),
        ('Exercise selection', 'Please select a relaxing breathing exercise. Select one of the three exercise buttons below.', None, 'select'),
        ('Selection confirmed', 'Exercise selected. We’ll continue shortly.', 3, 'speech'),
        ('Preparation', 'Sit with your back supported and your feet flat on the floor. Rest your arm comfortably at heart level.', 3, 'speech'),
        ('Breathing introduction', 'We’ll take five minutes of relaxing breathing exercises before the first measurement.', 3, 'speech'),
        ('Guided breathing', 'Follow the breathing guide. Continue for 5 minutes.', 300, 'breathe'),
        ('Normal breathing', 'Your preparation time is complete. Start to breathe normally again.', 60, 'normal'),
        ('First measurement', 'Take the first blood pressure measurement when you are ready.', 60, 'measure'),
        ('Between measurements', 'When the measurement is complete, please remain still and continue to breathe normally.', 60, 'normal'),
        ('Second measurement', 'Take the second measurement when you are ready.', 60, 'measure'),
        ('Completion', 'All done. Your measurements have been recorded on your blood pressure monitor. You may now synchronise these readings into the Mea Tabula application and review them whenever you wish.', 3, 'speech'),
        ('Close guidance', 'You may now close the Prompted BP Assistant window.', None, 'done'),
    ]

    def begin_sequence(self):
        self.reset()
        self.sequence_active = True
        self.begin_button.setEnabled(False)
        self.show_stage(1)
        self.stage_timer.start()

    def show_stage(self, index):
        self.stage_generation += 1
        self.stage_index = index
        title, message, duration, kind = self.STAGES[index]
        self.stage_started = time.perf_counter()
        self.awaiting_speech = kind not in ('ready', 'done')
        self.speech_completed = False
        self.exercise_chosen = False
        self.stage_timer_active = False
        self.stage_paused = False
        self.paused_at = None
        self.prompt_title.setText(f'Step {index + 1:02d} / 14 | {title}')
        self.prompt_label.setText(message)
        if kind == 'done':
            self.awaiting_speech = True
        # The prompt remains visible until actual audio playback ends.
        self.canvas.update()
        if self.awaiting_speech:
            self.start_piper_speech(message, index, self.stage_generation)

    def stop_speech(self):
        self.pending_speech = None
        self.playback_generation = None
        self.speech_player.stop()
        self.speech_player.setSource(QUrl())
        if self.piper_process is not None:
            proc = self.piper_process
            self.piper_process = None
            if proc.state() != QProcess.ProcessState.NotRunning:
                proc.kill()
            proc.deleteLater()

    def speech_error(self, detail):
        # Fail closed: no timer starts and no prompt is skipped on an error.
        print('Piper speech error:', detail, file=sys.stderr)
        self.prompt_label.setText(self.STAGES[self.stage_index][1] +
                                  '\nSpeech error: ' + str(detail) +
                                  '\nReset and check the Piper configuration.')

    def start_piper_speech(self, text, stage_id, generation):
        self.stop_speech()
        if not self.piper_exe.is_file() or not self.piper_model.is_file():
            self.speech_error('Piper executable or Cori model not found.')
            return
        if not Path(str(self.piper_model) + '.json').is_file():
            self.speech_error('Cori voice configuration not found.')
            return
        output = Path(self.speech_folder.name) / f'prompt_{generation}.wav'
        self.pending_wav = output
        self.pending_speech = (stage_id, generation)
        proc = QProcess(self)
        self.piper_process = proc
        proc.setWorkingDirectory(str(self.piper_exe.parent))
        proc.setProgram(str(self.piper_exe))
        proc.setArguments(['--model', str(self.piper_model),
                           '--output_file', str(output)])
        proc.started.connect(lambda p=proc, t=text: self.write_piper_text(p, t))
        proc.finished.connect(lambda code, status, p=proc, token=(stage_id, generation):
                              self.on_piper_finished(p, token, code, status))
        proc.errorOccurred.connect(lambda error, p=proc, token=(stage_id, generation):
                                   self.on_piper_error(p, token, error))
        proc.start()

    def write_piper_text(self, proc, text):
        if proc is not self.piper_process:
            return
        proc.write((text + '\n').encode('utf-8'))
        proc.closeWriteChannel()

    def on_piper_error(self, proc, token, error):
        if proc is self.piper_process and token == self.pending_speech:
            self.speech_error(proc.errorString())

    def on_piper_finished(self, proc, token, code, status):
        if proc is not self.piper_process or token != self.pending_speech:
            return
        self.piper_process = None
        details = bytes(proc.readAllStandardError()).decode('utf-8', 'replace')
        proc.deleteLater()
        if code != 0 or status != QProcess.ExitStatus.NormalExit:
            self.speech_error(details.strip() or f'Piper exited with code {code}')
            return
        if not self.pending_wav.is_file() or self.pending_wav.stat().st_size < 44:
            self.speech_error('No valid WAV was generated.')
            return
        self.playback_generation = token
        self.speech_player.setSource(QUrl.fromLocalFile(str(self.pending_wav)))
        if not self.stage_paused:
            self.speech_player.play()

    def on_speech_media_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            token = self.playback_generation
            self.playback_generation = None
            if token is not None and token == self.pending_speech:
                self.pending_speech = None
                self.speech_finished(*token)
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            if self.playback_generation is not None:
                self.speech_error('Generated WAV cannot be played.')

    def on_speech_error(self, error, text):
        if self.playback_generation is not None:
            self.speech_error(text)

    def simulate_speech_finished(self):
        if self.sequence_active and self.awaiting_speech and not self.stage_paused:
            self.speech_finished(self.stage_index, self.stage_generation)

    def speech_finished(self, stage_id, generation):
        """Future Piper callback contract; ignore duplicate or stale events."""
        if (not self.sequence_active or self.stage_paused or
                stage_id != self.stage_index or generation != self.stage_generation or
                not self.awaiting_speech):
            return
        self.awaiting_speech = False
        self.speech_completed = True
        title, message, duration, kind = self.STAGES[self.stage_index]
        if kind == 'select':
            if self.exercise_chosen:
                self.show_stage(self.stage_index + 1)
        elif kind == 'done':
            self.sequence_active = False
            self.stage_timer.stop()
            self.begin_button.setEnabled(True)
            self.begin_button.setText('Begin New Guided Session')
        elif kind == 'speech':
            self.show_stage(self.stage_index + 1)
        else:
            # Start activity timing only after the speech has finished.
            self.stage_started = time.perf_counter()
            self.stage_timer_active = True
            if kind == 'breathe' and not self.running:
                self.toggle()

    def stage_tick(self):
        if not self.sequence_active or self.stage_paused or not self.stage_timer_active:
            return
        title, message, duration, kind = self.STAGES[self.stage_index]
        if kind == 'breathe':
            if self.elapsed >= SESSION:
                self.stage_timer_active = False
                self.show_stage(self.stage_index + 1)
            return
        elapsed = time.perf_counter() - self.stage_started
        if kind in ('normal', 'measure'):
            remaining = max(0, math.ceil(duration - elapsed))
            self.session.setText(f'{remaining // 60:02d}:{remaining % 60:02d}')
            self.rate.setText('Natural' if kind == 'normal' else '—')
            self.cycles.setText('—')
            self.canvas.update()
        if duration is not None and elapsed >= duration:
            self.stage_timer_active = False
            self.show_stage(self.stage_index + 1)

    def closeEvent(self, event):
        self.reset()
        self.speech_folder.cleanup()
        event.accept()

    def stats(self):
        duration = sum(p[1] for p in MODES[self.mode])
        return duration, 60 / duration, round(SESSION / duration)

    def refresh(self):
        duration, bpm, total = self.stats()
        remaining = max(0, math.ceil(SESSION - self.elapsed))
        self.session.setText(f'{remaining // 60}:{remaining % 60:02d}')
        self.rate.setText(f'{bpm:.1f} bpm')
        completed = self.elapsed >= SESSION
        shown = total if completed else (0 if self.elapsed == 0 else min(total, int(self.elapsed // duration) + 1))
        self.cycles.setText(f'{shown} / {total}')
        self.canvas.update()

    def sound(self, key):
        if self.audio_toggle.isChecked():
            self.audio.play(key)

    def phase_state(self):
        phases = MODES[self.mode]
        cycle = sum(p[1] for p in phases)
        cycle_idx = int(self.elapsed // cycle)
        t = self.elapsed % cycle
        accumulated = 0
        for idx, phase in enumerate(phases):
            if t < accumulated + phase[1]:
                return cycle_idx, idx, phase[0]
            accumulated += phase[1]
        return cycle_idx, 0, phases[0][0]

    def audio_step(self):
        cycle_idx, phase_idx, name = self.phase_state()
        phase_id = (cycle_idx, phase_idx)
        second = int(self.elapsed)
        if phase_id != self.last_phase:
            self.sound(name + '_chime')
            self.last_phase = phase_id
            self.last_second = second
        elif second != self.last_second:
            self.sound(name + '_tick')
            self.last_second = second

    def toggle(self):
        if self.sequence_active and self.stage_index != 7:
            if not self.stage_paused:
                self.stage_paused = True
                self.paused_at = time.perf_counter()
                self.play_button.setText('▶  Resume')
                self.speech_player.pause()
            else:
                delta = time.perf_counter() - self.paused_at
                self.stage_started += delta
                self.stage_paused = False
                self.paused_at = None
                self.play_button.setText('Ⅱ  Pause')
                if self.playback_generation is not None:
                    self.speech_player.play()
            return
        if self.sequence_active and self.stage_index == 7 and not self.stage_timer_active:
            return
        if self.elapsed >= SESSION:
            self.reset()
        self.running = not self.running
        if self.running:
            self.last_tick = time.perf_counter()
            self.play_button.setText('Ⅱ  Pause')
            self.audio_step()
            self.timer.start()
        else:
            self.timer.stop(); self.last_tick = None
            self.play_button.setText('▶  Resume')
        self.refresh()

    def advance(self):
        if not self.running:
            return
        now = time.perf_counter()
        self.elapsed += max(0, now - self.last_tick)
        self.last_tick = now
        if self.elapsed >= SESSION:
            self.elapsed = SESSION; self.running = False
            self.timer.stop(); self.play_button.setText('▶  Restart')
            self.sound('complete')
        else:
            self.audio_step()
        self.refresh()

    def reset(self):
        self.stop_speech()
        self.stage_generation += 1
        self.sequence_active = False
        self.awaiting_speech = False
        self.speech_completed = False
        self.stage_timer_active = False
        self.stage_paused = False
        self.paused_at = None
        self.stage_timer.stop()
        if hasattr(self, 'begin_button'):
            self.begin_button.setEnabled(True)
            self.prompt_title.setText('Step 01 / 14 | Ready')
            self.prompt_label.setText('Select Begin Guided Session to start prompts.')
        self.stage_index = 0
        self.timer.stop(); self.running = False; self.elapsed = 0.0
        self.last_tick = None; self.last_phase = None; self.last_second = None
        self.play_button.setText('▶  Start')
        self.refresh()

    def change_mode(self, mode):
        if self.sequence_active and self.stage_index != 3:
            return
        self.mode = mode
        for key, btn in self.buttons.items():
            btn.setChecked(key == mode)
        if self.sequence_active and self.stage_index == 3:
            # Selection is recorded independently of speech completion.
            self.exercise_chosen = True
            if self.speech_completed:
                self.show_stage(4)
        else:
            self.reset()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = Window(); window.show()
    sys.exit(app.exec())
