"""
Image based feature alignment
Credits: https://www.learnopencv.com/image-alignment-feature-based-using-opencv-c-python/
"""
import cv2
import numpy as np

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
        self.transform_2_d = options.get("2d", False)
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

        # Match features.
        matcher = cv2.DescriptorMatcher_create(
            cv2.DESCRIPTOR_MATCHER_BRUTEFORCE_HAMMING
        )

        # create BFMatcher object (alternate matcher)
        # matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

        matches = np.array(matcher.match(from_descriptors, self.to_descriptors, None))

        # Sort matches by score
        matches = sorted(matches, key=lambda x: x.distance, reverse=False)

        # Remove not so good matches
        num_good_matches = int(len(matches) * self.good_match_percent)
        matches = matches[:num_good_matches]

        # Draw top matches
        if config.outputs.show_image_level > 2:
            im_matches = cv2.drawMatches(
                image, from_keypoints, self.ref_img, self.to_keypoints, matches, None
            )
            InteractionUtils.show("Aligning", im_matches, resize=True, config=config)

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
            if self.hi_res_output:
                return self._apply_hires_affine(m, _file_path)
            return cv2.warpAffine(image, m, (width, height))

        # Use homography
        h, _mask = cv2.findHomography(points1, points2, cv2.RANSAC)

        if self.hi_res_output:
            return self._apply_hires_homography(h, _file_path)
        return cv2.warpPerspective(image, h, (width, height))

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
