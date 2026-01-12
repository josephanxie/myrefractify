#include "ControlWindow.h"
#include <QApplication>
#include <QSurfaceFormat> // Import needed

int main(int argc, char *argv[]) {
  // Disable High DPI scaling - causes viewport mismatch issues
  // QCoreApplication::setAttribute(Qt::AA_EnableHighDpiScaling);
  // QCoreApplication::setAttribute(Qt::AA_UseHighDpiPixmaps);

  // Set global default format for QOpenGLWidget transparency
  QSurfaceFormat format;
  format.setAlphaBufferSize(8);
  format.setDepthBufferSize(24);
  format.setStencilBufferSize(8);
  format.setVersion(3, 3);
  format.setProfile(QSurfaceFormat::CoreProfile);
  QSurfaceFormat::setDefaultFormat(format);

  QApplication a(argc, argv);

  ControlWindow w;
  w.show();

  return a.exec();
}
