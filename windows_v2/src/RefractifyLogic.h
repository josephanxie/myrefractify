#pragma once
#include <utility>

class RefractifyLogic {
public:
  RefractifyLogic();

  /**
   * @brief Calculates the blur radius in pixels for Blue and Green channels.
   *
   * @param res_x Screen resolution width (px)
   * @param res_y Screen resolution height (px)
   * @param diag_inch Screen diagonal size (inches)
   * @param screen_distance_cm Distance from eye to screen (cm)
   * @param pupil_size_mm Pupil size (mm), default 6.5
   * @return std::pair<float, float> {blur_blue, blur_green}
   */
  std::pair<float, float> calculate_blur_radii(int res_x, int res_y,
                                               float diag_inch,
                                               float screen_distance_cm,
                                               float pupil_size_mm = 6.5f);

  void set_diopter(float d) { m_myopia = d; }

private:
  float m_myopia = 0.0f; // User's myopia in Diopters

  // LCA constants (Diopters)
  float lca_nat_r = -0.23f;
  float lca_nat_g = 0.24f;
  float lca_nat_b = 1.10f;

  float shift;
  float lca_rif_r;
  float lca_rif_g;
  float lca_rif_b;

  const float BLUR_SCALE_FACTOR = 0.32f;
};
