#version 330 core

in vec2 UV;
out vec4 fragColor;

uniform sampler2D screenTexture;
uniform float sigmaBlue;
uniform float sigmaGreen;
uniform bool horizontal; // Pass direction for separable blur
uniform float pixelWidth; // 1.0 / width
uniform float pixelHeight; // 1.0 / height
uniform float strength; // 0.0 to 1.0 (Alpha)

// Standard Gaussian weight calculation
float gaussian(float x, float sigma) {
    return (1.0 / (2.506628 * sigma)) * exp(-(x * x) / (2.0 * sigma * sigma));
}

void main() {
    // Use UV directly - texture should be correct orientation from D3D
    
    // If no blur needed, just sample
    if (sigmaBlue < 0.1 && sigmaGreen < 0.1) {
        fragColor = texture(screenTexture, UV);
        return;
    }

    vec4 centerColor = texture(screenTexture, UV);
    
    // Blur Green channel
    float blurG = 0.0;
    float weightSumG = 0.0;
    
    // Blur Blue channel
    float blurB = 0.0;
    float weightSumB = 0.0;
    
    // Kernel Radius - typically 3*sigma
    // Optimized: Calculate kernel size based on max sigma
    float maxSigma = max(sigmaBlue, sigmaGreen);
    int kSize = int(ceil(maxSigma * 3.0));
    
    // Hard Limit for performance (e.g. 20 pixels radius)
    if (kSize > 20) kSize = 20;

    for (int i = -kSize; i <= kSize; ++i) {
        float offset = float(i);
        vec2 uvOffset;
        
        if (horizontal) {
            uvOffset = vec2(offset * pixelWidth, 0.0);
        } else {
            uvOffset = vec2(0.0, offset * pixelHeight);
        }
        
        vec4 sampleColor = texture(screenTexture, UV + uvOffset);
        
        // Calculate weights
        if (sigmaGreen > 0.1) {
            float wG = gaussian(offset, sigmaGreen);
            blurG += sampleColor.g * wG;
            weightSumG += wG;
        }
        
        if (sigmaBlue > 0.1) {
            float wB = gaussian(offset, sigmaBlue);
            blurB += sampleColor.b * wB;
            weightSumB += wB;
        }
    }
    
    vec4 result = centerColor;
    
    if (sigmaGreen > 0.1 && weightSumG > 0.0) {
        result.g = blurG / weightSumG;
    }
    
    if (sigmaBlue > 0.1 && weightSumB > 0.0) {
        result.b = blurB / weightSumB;
    }
    
    fragColor = vec4(result.rgb, strength);
}
