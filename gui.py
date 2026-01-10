
import sys
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QDoubleSpinBox, QPushButton, QSlider, 
                             QGroupBox, QCheckBox, QSpinBox)
from PyQt6.QtCore import Qt, QSettings, QTimer
from PyQt6.QtGui import QIcon

class RefractifyConfig(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.settings = QSettings("Refractify", "WindowsApp")
        
        # Safety Timer
        self.safety_timer = QTimer()
        self.safety_timer.timeout.connect(self.safety_tick)
        self.safety_countdown = 10
        
        self.initUI()
        self.load_settings()

    def initUI(self):
        self.setWindowTitle("Refractify Control Panel")
        self.resize(300, 450)
        
        layout = QVBoxLayout()
        
        # Monitor Info Group
        monitor_group = QGroupBox("Monitor Settings")
        monitor_layout = QVBoxLayout()
        
        # Screen Size (Diagonal Inch)
        size_layout = QHBoxLayout()
        size_layout.addWidget(QLabel("Screen Diagonal (inch):"))
        self.spin_diag = QDoubleSpinBox()
        self.spin_diag.setRange(10, 100)
        self.spin_diag.setValue(24.0)
        self.spin_diag.setSingleStep(0.5)
        size_layout.addWidget(self.spin_diag)
        monitor_layout.addLayout(size_layout)
        
        # Distance (cm)
        dist_layout = QHBoxLayout()
        dist_layout.addWidget(QLabel("Viewing Distance (cm):"))
        self.spin_dist = QDoubleSpinBox()
        self.spin_dist.setRange(10, 200)
        self.spin_dist.setValue(50.0)
        dist_layout.addWidget(self.spin_dist)
        monitor_layout.addLayout(dist_layout)
        
        # Manual Scaling Override (For tricky DPI situations)
        scale_layout = QHBoxLayout()
        scale_layout.addWidget(QLabel("Force Scale (1.0 = Auto):"))
        self.spin_scale = QDoubleSpinBox()
        self.spin_scale.setRange(0.5, 3.0)
        self.spin_scale.setValue(1.0)
        self.spin_scale.setSingleStep(0.1)
        self.spin_scale.setToolTip("Use this if overlay is too small/large. Try 1.25 or 1.5 for High DPI.")
        scale_layout.addWidget(self.spin_scale)
        monitor_layout.addLayout(scale_layout)
        
        # Max FPS Limit
        fps_layout = QHBoxLayout()
        fps_layout.addWidget(QLabel("Max FPS:"))
        self.spin_fps = QSpinBox()
        self.spin_fps.setRange(1, 165)
        self.spin_fps.setValue(60)
        self.spin_fps.setToolTip("Limit frame rate to save CPU/GPU. (e.g., 30 for documents)")
        fps_layout.addWidget(self.spin_fps)
        monitor_layout.addLayout(fps_layout)
        
        monitor_group.setLayout(monitor_layout)
        layout.addWidget(monitor_group)
        
        # Effect Settings Group
        effect_group = QGroupBox("Effect Settings")
        effect_layout = QVBoxLayout()
        
        # Strength Slider
        strength_layout = QHBoxLayout()
        strength_layout.addWidget(QLabel("Strength:"))
        self.slider_strength = QSlider(Qt.Orientation.Horizontal)
        self.slider_strength.setRange(0, 100)
        self.slider_strength.setValue(0)
        self.label_strength_val = QLabel("0%")
        strength_layout.addWidget(self.slider_strength)
        strength_layout.addWidget(self.label_strength_val)
        effect_layout.addLayout(strength_layout)
        
        self.slider_strength.valueChanged.connect(self.update_strength_label)
        
        # Pupil Size
        pupil_layout = QHBoxLayout()
        pupil_layout.addWidget(QLabel("Pupil Size (mm):"))
        self.spin_pupil = QDoubleSpinBox()
        self.spin_pupil.setRange(2.0, 9.0)
        self.spin_pupil.setValue(6.5)
        pupil_layout.addWidget(self.spin_pupil)
        effect_layout.addLayout(pupil_layout)
        
        effect_group.setLayout(effect_layout)
        layout.addWidget(effect_group)
        
        # Actions
        self.btn_apply = QPushButton("Apply / Update Overlay")
        self.btn_apply.clicked.connect(self.apply_settings)
        layout.addWidget(self.btn_apply)
        
        self.btn_toggle = QPushButton("Start Overlay")
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.clicked.connect(self.toggle_overlay)
        layout.addWidget(self.btn_toggle)
        
        # Confirmation Button (Hidden by default)
        self.btn_confirm = QPushButton("Confirm (Keep Overlay)")
        self.btn_confirm.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_confirm.clicked.connect(self.confirm_overlay)
        self.btn_confirm.hide()
        layout.addWidget(self.btn_confirm)

        self.setLayout(layout)

    def update_strength_label(self, val):
        self.label_strength_val.setText(f"{val}%")
        self.apply_settings() # Live update

    def apply_settings(self):
        diag = self.spin_diag.value()
        dist = self.spin_dist.value()
        pupil = self.spin_pupil.value()
        strength = self.slider_strength.value() / 100.0
        scale_override = self.spin_scale.value()
        fps_limit = self.spin_fps.value()
        
        # Save config
        self.save_settings()
        
        # Notify controller
        self.controller.update_config(diag, dist, pupil, strength, scale_override, fps_limit)

    def toggle_overlay(self):
        if self.btn_toggle.isChecked():
            # Start
            self.btn_toggle.setText("Stop Overlay")
            self.controller.start_overlay()
            self.apply_settings()
            
            # Start Safety Countdown
            self.start_safety_countdown()
        else:
            # Stop
            self.stop_safety_countdown() # Clean up if cancelled manually
            self.btn_toggle.setText("Start Overlay")
            self.controller.stop_overlay()
            self.btn_confirm.hide()

    def start_safety_countdown(self):
        self.safety_countdown = 10
        self.btn_confirm.setText(f"Confirm Display OK? ({self.safety_countdown}s)")
        self.btn_confirm.show()
        self.safety_timer.start(1000)

    def stop_safety_countdown(self):
        self.safety_timer.stop()
        self.btn_confirm.hide()

    def safety_tick(self):
        self.safety_countdown -= 1
        if self.safety_countdown <= 0:
            # Time expired! Revert!
            self.safety_timer.stop()
            self.btn_confirm.hide()
            
            # Programmatically click toggle (uncheck it)
            if self.btn_toggle.isChecked():
                self.btn_toggle.animateClick() # Or setChecked(False) + call handler
                # toggle_overlay handler will deal with stopping the controller
        else:
            self.btn_confirm.setText(f"Confirm Display OK? ({self.safety_countdown}s)")

    def confirm_overlay(self):
        # User confirmed it's working
        self.safety_timer.stop()
        self.btn_confirm.hide()
        # Keep overlay running (do nothing else)

    def save_settings(self):
        self.settings.setValue("diag_inch", self.spin_diag.value())
        self.settings.setValue("dist_cm", self.spin_dist.value())
        self.settings.setValue("pupil_mm", self.spin_pupil.value())
        self.settings.setValue("strength", self.slider_strength.value())
        self.settings.setValue("scale_override", self.spin_scale.value())
        self.settings.setValue("fps_limit", self.spin_fps.value())

    def load_settings(self):
        self.spin_diag.setValue(float(self.settings.value("diag_inch", 24.0)))
        self.spin_dist.setValue(float(self.settings.value("dist_cm", 50.0)))
        self.spin_pupil.setValue(float(self.settings.value("pupil_mm", 6.5)))
        self.spin_scale.setValue(float(self.settings.value("scale_override", 1.0)))
        self.spin_fps.setValue(int(self.settings.value("fps_limit", 60)))
        val = int(self.settings.value("strength", 0))
        self.slider_strength.setValue(val)
        self.update_strength_label(val)
