#include "ControlWindow.h"
#include <QCoreApplication>
#include <QGroupBox>
#include <QTimer>

ControlWindow::ControlWindow() : m_overlay(nullptr), m_revertTime(10) {
  setWindowTitle("Refractify Control Panel");
  resize(300, 450);

  QVBoxLayout *layout = new QVBoxLayout(this);

  // Monitor Settings
  QGroupBox *grpMonitor = new QGroupBox("Monitor Settings");
  QVBoxLayout *layMonitor = new QVBoxLayout();

  // Diagonal
  QHBoxLayout *hDiag = new QHBoxLayout();
  hDiag->addWidget(new QLabel("Screen Diagonal (inch):"));
  m_spinDiag = new QDoubleSpinBox();
  m_spinDiag->setRange(10, 100);
  m_spinDiag->setValue(24.0);
  m_spinDiag->setSingleStep(0.5);
  hDiag->addWidget(m_spinDiag);
  layMonitor->addLayout(hDiag);

  // Distance
  QHBoxLayout *hDist = new QHBoxLayout();
  hDist->addWidget(new QLabel("Viewing Distance (cm):"));
  m_spinDist = new QDoubleSpinBox();
  m_spinDist->setRange(10, 200);
  m_spinDist->setValue(50.0);
  hDist->addWidget(m_spinDist);
  layMonitor->addLayout(hDist);

  // FPS
  QHBoxLayout *hFps = new QHBoxLayout();
  hFps->addWidget(new QLabel("Max FPS:"));
  m_spinFps = new QSpinBox();
  m_spinFps->setRange(1, 165);
  m_spinFps->setValue(60);
  hFps->addWidget(m_spinFps);
  layMonitor->addLayout(hFps);

  grpMonitor->setLayout(layMonitor);
  layout->addWidget(grpMonitor);

  // Effect Settings
  QGroupBox *grpEffect = new QGroupBox("Effect Settings");
  QVBoxLayout *layEffect = new QVBoxLayout();

  // Strength
  QHBoxLayout *hStr = new QHBoxLayout();
  hStr->addWidget(new QLabel("Strength:"));
  m_sliderStrength = new QSlider(Qt::Horizontal);
  m_sliderStrength->setRange(0, 100);
  m_sliderStrength->setValue(30); // Default 30%
  hStr->addWidget(m_sliderStrength);
  m_lblStrength = new QLabel("30%");
  hStr->addWidget(m_lblStrength);
  layEffect->addLayout(hStr);

  // Pupil
  QHBoxLayout *hPup = new QHBoxLayout();
  hPup->addWidget(new QLabel("Pupil Size (mm):"));
  m_spinPupil = new QDoubleSpinBox();
  m_spinPupil->setRange(2.0, 9.0);
  m_spinPupil->setValue(6.5);
  hPup->addWidget(m_spinPupil);
  layEffect->addLayout(hPup);

  grpEffect->setLayout(layEffect);
  layout->addWidget(grpEffect);

  // Buttons
  m_btnToggle = new QPushButton("Start Overlay");
  m_btnToggle->setCheckable(true);
  layout->addWidget(m_btnToggle);

  m_btnConfirm = new QPushButton("Confirm Display OK? (10s)");
  m_btnConfirm->setStyleSheet(
      "background-color: #4CAF50; color: white; font-weight: bold;");
  m_btnConfirm->hide();
  layout->addWidget(m_btnConfirm);

  // Connects
  connect(m_spinDiag, &QDoubleSpinBox::valueChanged, this,
          &ControlWindow::applySettings);
  connect(m_spinDist, &QDoubleSpinBox::valueChanged, this,
          &ControlWindow::applySettings);
  connect(m_spinPupil, &QDoubleSpinBox::valueChanged, this,
          &ControlWindow::applySettings);
  connect(m_spinFps, &QSpinBox::valueChanged, this,
          &ControlWindow::applySettings);
  connect(m_sliderStrength, &QSlider::valueChanged, this, [this](int val) {
    m_lblStrength->setText(QString::number(val) + "%");
    applySettings();
  });

  connect(m_btnToggle, &QPushButton::toggled, this, &ControlWindow::onToggle);
  connect(m_btnConfirm, &QPushButton::clicked, this, &ControlWindow::onConfirm);

  m_revertTimer = new QTimer(this);
  m_revertTimer->setInterval(1000);
  connect(m_revertTimer, &QTimer::timeout, this, &ControlWindow::onRevertTick);

  m_overlay = new OverlayWindow();
}

ControlWindow::~ControlWindow() {
  if (m_overlay)
    delete m_overlay;
}

void ControlWindow::applySettings() {
  if (!m_overlay)
    return;
  m_overlay->SetDiag(m_spinDiag->value());
  m_overlay->SetDistance(m_spinDist->value());
  m_overlay->SetPupil(m_spinPupil->value());
  m_overlay->SetStrength(m_sliderStrength->value() / 100.0f);
  m_overlay->SetFPS(m_spinFps->value());
}

void ControlWindow::onToggle(bool checked) {
  if (checked) {
    m_btnToggle->setText("Stop Overlay");
    m_overlay->showFullScreen();
    applySettings();

    // Start Revert Countdown
    m_revertTime = 10;
    m_btnConfirm->setText(
        QString("Confirm Display OK? (%1s)").arg(m_revertTime));
    m_btnConfirm->show();
    m_revertTimer->start();
  } else {
    m_btnToggle->setText("Start Overlay");
    m_overlay->hide();
    m_revertTimer->stop();
    m_btnConfirm->hide();
  }
}

void ControlWindow::onConfirm() {
  m_revertTimer->stop();
  m_btnConfirm->hide();
}

void ControlWindow::onRevertTick() {
  m_revertTime--;
  if (m_revertTime <= 0) {
    // Revert
    m_btnToggle->setChecked(false);
  } else {
    m_btnConfirm->setText(
        QString("Confirm Display OK? (%1s)").arg(m_revertTime));
  }
}
