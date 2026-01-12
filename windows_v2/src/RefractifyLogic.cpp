#include "RefractifyLogic.h"
#include <algorithm>
#include <cmath>

RefractifyLogic::RefractifyLogic() {
  // Shift so Red is in focus (0 Diopters relative)
  shift = -lca_nat_r;

  lca_rif_r = lca_nat_r + shift; // Should be 0
  lca_rif_g = lca_nat_g + shift;
  lca_rif_b = lca_nat_b + shift;
}

std::pair<float, float>
RefractifyLogic::calculate_blur_radii(int res_x, int res_y, float diag_inch,
                                      float screen_distance_cm,
                                      float pupil_size_mm) {
  if (res_x == 0 || diag_inch == 0) {
    return {0.0f, 0.0f};
  }

  // Convert units
  float screen_distance_mm = screen_distance_cm * 10.0f;

  // Pixel density
  float diag_px = std::sqrt(static_cast<float>(res_x * res_x + res_y * res_y));
  float diag_mm = diag_inch * 25.4f;
  float mm_per_px = diag_mm / diag_px;
  float pix_mm = mm_per_px;

  auto get_blur_for_lca = [&](float lca_diopters) -> float {
    // Thin lens equation / Defocus blur circle calculation
    float G;
    // Power needed to focus at screen distance: 1000/dist
    // Available power = Accommodation + Myopia ?
    // Simplified model:
    // Defocus = Power_Need - Power_Eye
    // Power_Eye (for Red) is adjusted by 'shift' to be perfect at screen? No.
    // Let's assume 'lca_diopters' is the chromatic aberration delta.
    // 'm_myopia' is the user's Refractive Error.
    // If myopia is high, they have TOO MUCH power.
    // combined_power here represents "NET Defocus Diopters"?
    // In V1: `combined_power = 1000.0 / dist + lca + myopia`
    float combined_power =
        1000.0f / screen_distance_mm + lca_diopters + m_myopia;

    if (std::abs(combined_power) < 1e-6f) {
      G = 1e9f; // Infinity
    } else {
      G = 1000.0f / combined_power;
    }

    if (std::abs(G) < 1e-6f) {
      return 0.0f;
    }

    // Circle of confusion calculation
    float circ_mm = std::abs(pupil_size_mm * ((screen_distance_mm - G) / G));

    return circ_mm / pix_mm;
  };

  float blur_b_raw = get_blur_for_lca(lca_rif_b);
  float blur_g_raw = get_blur_for_lca(lca_rif_g);

  // Apply scaling factor
  float blur_b = blur_b_raw * BLUR_SCALE_FACTOR;
  float blur_g = blur_g_raw * BLUR_SCALE_FACTOR;

  return {blur_b, blur_g};
}
