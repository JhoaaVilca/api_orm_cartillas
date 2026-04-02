"""
Image based feature alignment
Credits: https://www.learnopencv.com/image-alignment-feature-based-using-opencv-c-python/
"""
import cv2
import numpy as np

from src.logger import logger
from src.processors.interfaces.ImagePreprocessor import ImagePreprocessor
from src.utils.image import ImageUtils
from src.utils.interaction import InteractionUtils
from src.constants.image_processing import (
    DEFAULT_MAX_FEATURES,
    DEFAULT_GOOD_MATCH_PERCENT
)


class FeatureBasedAlignment(ImagePreprocessor):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        options = self.options
        config = self.tuning_config

        # process reference image
        self.ref_path = self.relative_dir.joinpath(options["reference"])
        ref_img = cv2.imread(str(self.ref_path), cv2.IMREAD_GRAYSCALE)

        self.proc_width = config.dimensions.processing_width
        self.proc_height = config.dimensions.processing_height

        self.ref_img = ImageUtils.resize_util(
            ref_img,
            self.proc_width,
            self.proc_height,
        )

        # Optional: output at a higher resolution than processing
        self.output_width = int(options.get("outputWidth", 0))
        self.output_height = int(options.get("outputHeight", 0))
        self.hi_res_output = self.output_width > 0 and self.output_height > 0
        if self.hi_res_output:
            self.ref_img_hires = ImageUtils.resize_util(
                ref_img, self.output_width, self.output_height
            )

        # get options with defaults
        self.max_features = int(options.get("maxFeatures", DEFAULT_MAX_FEATURES))
        self.good_match_percent = options.get("goodMatchPercent", DEFAULT_GOOD_MATCH_PERCENT)
        self.lowe_ratio = float(options.get("loweRatio", 0.0))  # 0 = disabled
        self.min_matches = int(options.get("minMatches", 10))
        self.transform_2_d = options.get("2d", False)
        # Alignment quality metadata (populated after apply_filter)
        self.alignment_quality = None
        # Extract keypoints and description of source image
        self.orb = cv2.ORB_create(self.max_features)
        self.to_keypoints, self.to_descriptors = self.orb.detectAndCompute(
            self.ref_img, None
        )

    def __str__(self):
        return self.ref_path.name

    def exclude_files(self):
        return [self.ref_path]

    def apply_filter(self, image, _file_path):
        config = self.tuning_config
        # Convert images to grayscale
        # im1Gray = cv2.cvtColor(im1, cv2.COLOR_BGR2GRAY)
        # im2Gray = cv2.cvtColor(im2, cv2.COLOR_BGR2GRAY)

        image = cv2.normalize(image, 0, 255, norm_type=cv2.NORM_MINMAX)

        # Detect ORB features and compute descriptors.
        from_keypoints, from_descriptors = self.orb.detectAndCompute(image, None)

        if from_descriptors is None or len(from_descriptors) < self.min_matches:
            logger.warning(
                "FeatureBasedAlignment: solo %d features detectados (min=%d)",
                0 if from_descriptors is None else len(from_descriptors),
                self.min_matches,
            )
            self.alignment_quality = {
                "matches": 0, "inliers": 0, "calidad": "FALLIDA",
                "error": "Insuficientes features en la imagen",
            }
            return image

        # Match features.
        matcher = cv2.DescriptorMatcher_create(
            cv2.DESCRIPTOR_MATCHER_BRUTEFORCE_HAMMING
        )

        # Use Lowe ratio test if configured, otherwise classic match
        if self.lowe_ratio > 0:
            knn_matches = matcher.knnMatch(from_descriptors, self.to_descriptors, k=2)
            matches = []
            for pair in knn_matches:
                if len(pair) == 2:
                    m, n = pair
                    if m.distance < self.lowe_ratio * n.distance:
                        matches.append(m)
            matches = sorted(matches, key=lambda x: x.distance)
        else:
            matches = list(matcher.match(from_descriptors, self.to_descriptors, None))
            matches = sorted(matches, key=lambda x: x.distance, reverse=False)
            num_good_matches = int(len(matches) * self.good_match_percent)
            matches = matches[:num_good_matches]

        # Draw top matches
        if config.outputs.show_image_level > 2:
            im_matches = cv2.drawMatches(
                image, from_keypoints, self.ref_img, self.to_keypoints, matches, None
            )
            InteractionUtils.show("Aligning", im_matches, resize=True, config=config)

        if len(matches) < self.min_matches:
            logger.warning(
                "FeatureBasedAlignment: solo %d matches buenos (min=%d)",
                len(matches), self.min_matches,
            )
            self.alignment_quality = {
                "matches": len(matches), "inliers": 0, "calidad": "FALLIDA",
                "error": f"Solo {len(matches)} matches (mínimo {self.min_matches})",
            }
            return image

        # Extract location of good matches
        points1 = np.zeros((len(matches), 2), dtype=np.float32)
        points2 = np.zeros((len(matches), 2), dtype=np.float32)

        for i, match in enumerate(matches):
            points1[i, :] = from_keypoints[match.queryIdx].pt
            points2[i, :] = self.to_keypoints[match.trainIdx].pt

        # Find homography
        height, width = self.ref_img.shape
        if self.transform_2_d:
            m, _inliers = cv2.estimateAffine2D(points1, points2)
            self.alignment_quality = {
                "matches": len(matches), "inliers": int(np.sum(_inliers)) if _inliers is not None else len(matches),
                "calidad": "BUENA",
            }
            if self.hi_res_output:
                return self._apply_hires_affine(m, _file_path)
            return cv2.warpAffine(image, m, (width, height))

        # Use homography
        h, _mask = cv2.findHomography(points1, points2, cv2.RANSAC)

        # Validate homography quality
        quality = self._validate_homography(h, _mask, width, height, len(matches))
        self.alignment_quality = quality
        if quality["calidad"] == "FALLIDA":
            logger.warning("FeatureBasedAlignment: homography inválida: %s", quality.get("error"))
            return image

        if self.hi_res_output:
            return self._apply_hires_homography(h, _file_path)
        return cv2.warpPerspective(image, h, (width, height))

    @staticmethod
    def _validate_homography(h, mask, width, height, total_matches):
        """Validate homography matrix quality."""
        if h is None:
            return {"matches": total_matches, "inliers": 0, "calidad": "FALLIDA",
                    "error": "findHomography retornó None"}

        inliers = int(np.sum(mask)) if mask is not None else 0
        inlier_ratio = inliers / total_matches if total_matches > 0 else 0

        # Check determinant (should be close to 1 for a reasonable transform)
        det = np.linalg.det(h)
        if abs(det) < 0.05 or abs(det) > 20:
            return {"matches": total_matches, "inliers": inliers, "calidad": "FALLIDA",
                    "determinante": float(det),
                    "error": f"Determinante de H anómalo: {det:.4f}"}

        # Check corner reprojection — transformed corners should form a valid quad
        corners = np.float32([[0, 0], [width, 0], [width, height], [0, height]]).reshape(-1, 1, 2)
        warped = cv2.perspectiveTransform(corners, h).reshape(-1, 2)

        # Check that warped corners are all within reasonable bounds
        for pt in warped:
            if pt[0] < -width * 0.5 or pt[0] > width * 1.5:
                return {"matches": total_matches, "inliers": inliers, "calidad": "FALLIDA",
                        "error": "Esquinas reproyectadas fuera de rango"}
            if pt[1] < -height * 0.5 or pt[1] > height * 1.5:
                return {"matches": total_matches, "inliers": inliers, "calidad": "FALLIDA",
                        "error": "Esquinas reproyectadas fuera de rango"}

        # Determine quality level
        calidad = "BUENA" if inlier_ratio > 0.4 else "REGULAR" if inlier_ratio > 0.2 else "BAJA"

        return {
            "matches": total_matches,
            "inliers": inliers,
            "inlier_ratio": round(inlier_ratio, 3),
            "determinante": round(float(det), 4),
            "calidad": calidad,
        }

    def _scale_homography(self, h):
        """Scale a homography from processing resolution to output resolution."""
        sx = self.output_width / self.proc_width
        sy = self.output_height / self.proc_height
        S = np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=np.float64)
        S_inv = np.array([[1/sx, 0, 0], [0, 1/sy, 0], [0, 0, 1]], dtype=np.float64)
        return S @ h @ S_inv

    def _apply_hires_homography(self, h, file_path):
        """Warp the original image at high resolution using scaled homography."""
        original = cv2.imread(str(file_path), cv2.IMREAD_GRAYSCALE)
        if original is None:
            # Fallback to processing resolution
            return cv2.warpPerspective(
                self.ref_img, np.eye(3), (self.proc_width, self.proc_height)
            )
        original = cv2.resize(original, (self.output_width, self.output_height))
        h_scaled = self._scale_homography(h)
        out_h, out_w = self.ref_img_hires.shape
        return cv2.warpPerspective(original, h_scaled, (out_w, out_h))

    def _apply_hires_affine(self, m, file_path):
        """Warp the original image at high resolution using scaled affine."""
        original = cv2.imread(str(file_path), cv2.IMREAD_GRAYSCALE)
        if original is None:
            return cv2.warpAffine(
                self.ref_img, np.eye(2, 3), (self.proc_width, self.proc_height)
            )
        original = cv2.resize(original, (self.output_width, self.output_height))
        sx = self.output_width / self.proc_width
        sy = self.output_height / self.proc_height
        S = np.array([[sx, 0, 0], [0, sy, 0]], dtype=np.float64)
        S_inv = np.array([[1/sx, 0, 0], [0, 1/sy, 0]], dtype=np.float64)
        m_scaled = S @ np.vstack([m, [0, 0, 1]])
        m_scaled = m_scaled[:2, :] @ np.vstack([S_inv, [0, 0, 1]])
        out_h, out_w = self.ref_img_hires.shape
        return cv2.warpAffine(original, m_scaled[:2], (out_w, out_h))
