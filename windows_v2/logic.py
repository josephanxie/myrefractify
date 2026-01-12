
import math

class RefractifyLogic:
    def __init__(self):
        # LCA constants (Diopters) from literature/source
        self.lca_nat_r = -0.23
        self.lca_nat_g = 0.24
        self.lca_nat_b = 1.10
        
        # Shift so Red is in focus (0 Diopters relative)
        self.shift = -self.lca_nat_r
        
        self.lca_rif_r = self.lca_nat_r + self.shift  # Should be 0
        self.lca_rif_g = self.lca_nat_g + self.shift
        self.lca_rif_b = self.lca_nat_b + self.shift
        
        # Calibration factor from source code
        self.BLUR_SCALE_FACTOR = 0.32

    def calculate_blur_radii(self, res_x, res_y, diag_inch, screen_distance_cm, pupil_size_mm=6.5):
        """
        Calculates the blur radius in pixels for Blue and Green channels.
        
        Args:
            res_x: Screen resolution width (px)
            res_y: Screen resolution height (px)
            diag_inch: Screen diagonal size (inches)
            screen_distance_cm: Distance from eye to screen (cm)
            pupil_size_mm: Pupil size (mm), default 6.5
            
        Returns:
            (blur_b, blur_g): Tuple of blur radii for Blue and Green channels in pixels.
        """
        if res_x == 0 or diag_inch == 0:
            return 0.0, 0.0

        # Convert units
        screen_distance_mm = screen_distance_cm * 10
        pupil_size_mm = pupil_size_mm 
        
        # Pixel density
        diag_px = math.sqrt(res_x**2 + res_y**2)
        diag_mm = diag_inch * 25.4
        mm_per_px = diag_mm / diag_px
        # pixel_size_mm = mm_per_px # effectively roughly width / res_x if aspect ratio matches
        
        # Use average pixel size (assuming square pixels)
        pix_mm = mm_per_px

        def get_blur_for_lca(lca_diompters):
            # Thin lens equation / Defocus blur circle calculation
            # G = Focused Distance ?
            # Source: G = 1000 / (1000 / screen + lca);
            # 1/G = 1/screen + lca_in_diopters
            # G is the distance where the eye is focused for this wavelength?
            
            if (1000.0 / screen_distance_mm + lca_diompters) == 0:
                G = 1e9 # Infinity
            else:
                G = 1000.0 / (1000.0 / screen_distance_mm + lca_diompters)
            
            # Similar triangles for blur circle on retina projected back? 
            # Source: circ = pupil * ((screen - G) / G);
            # This looks like simple geometric optics for circle of confusion.
            # If G is the focal plane, and Screen is the object plane.
            
            if G == 0: 
                return 0
                
            circ_mm = abs(pupil_size_mm * ((screen_distance_mm - G) / G))
            
            return circ_mm / pix_mm

        blur_b_raw = get_blur_for_lca(self.lca_rif_b)
        blur_g_raw = get_blur_for_lca(self.lca_rif_g)
        
        # Apply scaling factor from original implementation
        blur_b = blur_b_raw * self.BLUR_SCALE_FACTOR
        blur_g = blur_g_raw * self.BLUR_SCALE_FACTOR
        
        return blur_b, blur_g
