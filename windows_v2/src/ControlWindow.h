#pragma once
#include "OverlayWindow.h"
#include <QDoubleSpinBox>
#include <QLabel>
#include <QPushButton>
#include <QSlider>
#include <QSpinBox>
#include <QTimer>
#include <QVBoxLayout>
#include <QWidget>


class ControlWindow : public QWidget {
  Q_OBJECT
public:
  ControlWindow();
  ~ControlWindow();

private slots:
  void applySettings();
  void onToggle(bool checked);
  void onConfirm();
  void onRevertTick();

private:
  OverlayWindow *m_overlay;

  QDoubleSpinBox *m_spinDiag;
  QDoubleSpinBox *m_spinDist;
  QDoubleSpinBox *m_spinPupil;
  QSpinBox *m_spinFps;
  QSlider *m_sliderStrength;
  QLabel *m_lblStrength;

  QPushButton *m_btnToggle;
  QPushButton *m_btnConfirm;

  QTimer *m_revertTimer;
  int m_revertTime;
};
