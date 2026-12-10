import io
import csv
import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter
import exifread
import streamlit as st


# --------- Helper functions ---------
def to_rgb(pil_img):
    if pil_img.mode != "RGB":
        return pil_img.convert("RGB")
    return pil_img


def ela_image(pil_img, quality=90):
    """Perform Error Level Analysis on a PIL image."""
    pil_img = to_rgb(pil_img)
    temp_io = io.BytesIO()
    pil_img.save(temp_io, "JPEG", quality=quality)
    temp_io.seek(0)
    compressed = Image.open(temp_io)

    diff = ImageChops.difference(pil_img, to_rgb(compressed))
    ela_img = ImageEnhance.Brightness(diff).enhance(30)
    return ela_img


def ela_stats(ela_img):
    """Return mean and std of ELA intensities."""
    arr = np.array(ela_img.convert("L"), dtype=np.float32)
    mean = float(arr.mean())
    std = float(arr.std())
    return mean, std


def noise_map(pil_img):
    """Simple noise/edge map using difference from blurred version."""
    gray = pil_img.convert("L")
    blurred = gray.filter(ImageFilter.GaussianBlur(radius=2))
    noise = ImageChops.difference(gray, blurred)
    noise = ImageEnhance.Brightness(noise).enhance(3)
    return noise


def frequency_spectrum(pil_img):
    """Compute log-magnitude frequency spectrum using FFT."""
    gray = np.array(pil_img.convert("L"), dtype=np.float32)
    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    magnitude_spectrum = np.log1p(np.abs(fshift))

    # 🔧 FIX: use np.ptp instead of magnitude_spectrum.ptp()
    mag_range = np.ptp(magnitude_spectrum)  # same as magnitude_spectrum.max() - magnitude_spectrum.min()

    mag_norm = 255 * (magnitude_spectrum - magnitude_spectrum.min()) / (mag_range + 1e-8)
    mag_norm = mag_norm.astype(np.uint8)
    return Image.fromarray(mag_norm)


def low_high_freq_ratio(pil_img, radius_ratio=0.25):
    """Very rough low/high frequency energy ratio from FFT."""
    gray = np.array(pil_img.convert("L"), dtype=np.float32)
    h, w = gray.shape
    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    mag = np.abs(fshift)

    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    max_r = dist.max()
    cutoff = radius_ratio * max_r

    low_mask = dist <= cutoff
    high_mask = dist > cutoff

    low_energy = mag[low_mask].mean() if low_mask.any() else 0.0
    high_energy = mag[high_mask].mean() if high_mask.any() else 0.0

    if high_energy == 0:
        return 0.0
    return float(low_energy / high_energy)


def jpeg_ghost_score(pil_img, test_quality=75):
    """
    JPEG ghost analysis.
    Recompresses the image and measures mean difference.
    Higher score → more recompression inconsistencies.
    """
    pil_img = to_rgb(pil_img)
    buf = io.BytesIO()
    pil_img.save(buf, "JPEG", quality=test_quality)
    buf.seek(0)
    rec = Image.open(buf)
    diff = ImageChops.difference(pil_img, to_rgb(rec))
    arr = np.array(diff.convert("L"), dtype=np.float32)
    return float(arr.mean())


def ela_heatmap(ela_img):
    """
    Create a color heatmap from the ELA grayscale image.
    Blue-ish = low change, green = medium, red = high change.
    """
    gray = np.array(ela_img.convert("L"), dtype=np.float32)

    # 🔧 FIX: use np.ptp instead of gray.ptp()
    gray_range = np.ptp(gray)  # same as gray.max() - gray.min()

    norm = (gray - gray.min()) / (gray_range + 1e-8)

    # Simple RGB mapping
    r = (255 * norm).astype(np.uint8)  # increases with intensity
    g = (255 * (1 - np.abs(norm - 0.5) * 2)).astype(np.uint8)  # peak in the middle
    b = (255 * (1 - norm)).astype(np.uint8)  # decreases with intensity

    heatmap = np.stack([r, g, b], axis=-1)
    return Image.fromarray(heatmap)


def read_exif(file_bytes):
    """Read EXIF metadata from image bytes."""
    tags = {}
    with io.BytesIO(file_bytes) as f:
        f.seek(0)
        tags_raw = exifread.process_file(f, details=False)

    for tag in tags_raw.keys():
        tags[tag] = str(tags_raw[tag])

    return tags


def metadata_flags(exif_tags):
    """
    Generate simple metadata tampering hints + a small score.
    """
    flags = []
    score = 0

    if not exif_tags:
        return ["No EXIF metadata present."], 1

    software = exif_tags.get("Image Software", "").lower()
    if software:
        if any(s in software for s in ["photoshop", "gimp", "canva", "pixelmator", "lightroom", "snapseed"]):
            flags.append(f"Edited with software: {exif_tags.get('Image Software')}")
            score += 2
        else:
            flags.append(f"Software field present: {exif_tags.get('Image Software')}")
            score += 1

    if "EXIF DateTimeOriginal" not in exif_tags:
        flags.append("Missing original capture time (EXIF DateTimeOriginal).")
        score += 1

    if "Image Make" not in exif_tags or "Image Model" not in exif_tags:
        flags.append("Missing camera make/model info.")
        score += 1

    return flags, score


def heuristic_classification(
    ela_mean, ela_std, freq_ratio, ghost_score, exif_tags, meta_flags, low_thr, high_thr
):
    """
    Heuristic using:
    - ELA mean
    - ELA std
    - low/high frequency energy ratio
    - JPEG ghost score
    - EXIF presence and metadata hints
    """
    has_exif = len(exif_tags) > 0

    # Base label from ELA mean
    if ela_mean < low_thr:
        label = "Likely Real"
        reason = (
            f"ELA mean {ela_mean:.2f} is below low threshold ({low_thr:.1f}); "
            "artifacts look globally low."
        )
    elif ela_mean < high_thr:
        label = "Uncertain"
        reason = (
            f"ELA mean {ela_mean:.2f} between {low_thr:.1f} and {high_thr:.1f}; "
            "could be lightly edited or recompressed."
        )
    else:
        label = "Possibly Fake / Heavily Edited"
        reason = (
            f"ELA mean {ela_mean:.2f} is above high threshold ({high_thr:.1f}); "
            "strong compression inconsistencies detected."
        )

    # ELA std (localized spikes)
    if ela_std > 25 and ela_mean >= high_thr:
        reason += f" ELA std {ela_std:.2f} is high, suggesting localized edits."

    # Frequency ratio (too much high frequency is sometimes suspicious)
    if freq_ratio < 0.6 and ela_mean >= high_thr:
        reason += (
            f" Low/high frequency ratio {freq_ratio:.2f} is low; "
            "spectrum looks unusually high-frequency-heavy."
        )

    # JPEG ghost
    if ghost_score > 15:
        reason += (
            f" JPEG ghost score {ghost_score:.2f} is relatively high; "
            "recompression reveals notable inconsistencies."
        )

    # Metadata
    has_exif = len(exif_tags) > 0
    if not has_exif and ela_mean >= high_thr:
        label = "Possibly AI-Generated / Edited"
        reason += " No EXIF metadata found, which is common for AI/exported images."

    if meta_flags:
        reason += " Metadata hints: " + " ".join(meta_flags[:2])  # limit length a bit

    return label, reason


def compute_suspicion_score(ela_mean, ela_std, freq_ratio, ghost_score, meta_score):
    """
    Combine several metrics into a single suspicion score in [0, 100].
    This is heuristic and purely for convenience, not a scientific metric.

    Higher:
    - ELA mean / std
    - JPEG ghost score
    - metadata suspicion
    Lower:
    - low/high frequency ratio (too low can be suspicious)
    """
    # Normalize each term roughly to 0–1
    ela_mean_norm = np.clip(ela_mean / 80.0, 0.0, 1.0)
    ela_std_norm = np.clip(ela_std / 40.0, 0.0, 1.0)
    ghost_norm = np.clip(ghost_score / 40.0, 0.0, 1.0)
    meta_norm = np.clip(meta_score / 4.0, 0.0, 1.0)

    # Frequency: lower ratio (more high freq) → higher suspicion
    freq_penalty = np.clip((0.8 - freq_ratio) / 0.8, 0.0, 1.0)

    # Weighted combination
    w_ela_mean = 0.30
    w_ela_std = 0.20
    w_freq = 0.20
    w_ghost = 0.20
    w_meta = 0.10

    score_0_1 = (
        w_ela_mean * ela_mean_norm
        + w_ela_std * ela_std_norm
        + w_freq * freq_penalty
        + w_ghost * ghost_norm
        + w_meta * meta_norm
    )

    score_0_1 = float(np.clip(score_0_1, 0.0, 1.0))
    return round(score_0_1 * 100, 1)


def resize_to_match(img_a, img_b):
    """
    Resize 'after' image to match 'before' size (or vice versa).
    Here we just resize b to a's size.
    """
    return img_b.resize(img_a.size)


# --------- Streamlit App ---------
st.set_page_config(page_title="Advanced  Image Forgery Detector", layout="wide")
st.title("🕵️ Advanced Fake Image Detection ")

st.write(
    "This tool uses **Error Level Analysis (ELA)**, **heatmaps**, **noise maps**, "
    "**frequency spectrum**, **JPEG ghost analysis**, and **EXIF metadata** to provide a "
    "rough heuristic on whether an image **might** be fake or edited.\n\n"
    "⚠️ This is *not* a forensic tool. Treat results as hints, not proof."
)

# ---- Sidebar controls ----
st.sidebar.header("⚙️ Analysis Settings")

ela_quality = st.sidebar.slider(
    "ELA JPEG quality (recompression)",
    min_value=50,
    max_value=100,
    value=90,
    step=1,
    help="Lower quality exaggerates artifacts; higher quality is more subtle.",
)

low_thr, high_thr = st.sidebar.slider(
    "ELA mean thresholds (low / high)",
    min_value=0.0,
    max_value=80.0,
    value=(15.0, 30.0),
    step=1.0,
    help="Below 'low' → likely real, between → uncertain, above 'high' → possibly fake/edited.",
)

ghost_quality = st.sidebar.slider(
    "JPEG ghost test quality",
    min_value=50,
    max_value=95,
    value=75,
    step=1,
    help="Recompression quality used for JPEG ghost analysis.",
)

show_heatmap = st.sidebar.checkbox("Show ELA heatmap", value=True)
show_noise = st.sidebar.checkbox("Show noise map", value=True)
show_freq = st.sidebar.checkbox("Show frequency spectrum", value=True)

uploaded_files = st.file_uploader(
    "Upload one or more images (JPEG/PNG)",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=True,
)

# Collect report rows for CSV
report_rows = []

# ---------- Part 1: Per-image analysis ----------
if uploaded_files:
    st.markdown("---")
    st.subheader(f"Analysing {len(uploaded_files)} image(s)")

    for idx, uploaded_file in enumerate(uploaded_files, start=1):
        st.markdown(f"### 📂 Image {idx}: `{uploaded_file.name}`")

        file_bytes = uploaded_file.read()
        pil_img = Image.open(io.BytesIO(file_bytes))
        pil_img = to_rgb(pil_img)

        # Analyses
        ela_img = ela_image(pil_img, quality=ela_quality)
        ela_mean, ela_std = ela_stats(ela_img)
        noise_img = noise_map(pil_img) if show_noise else None
        freq_img = frequency_spectrum(pil_img) if show_freq else None
        freq_ratio = low_high_freq_ratio(pil_img)
        ghost_score = jpeg_ghost_score(pil_img, test_quality=ghost_quality)
        heatmap_img = ela_heatmap(ela_img) if show_heatmap else None

        try:
            exif_tags = read_exif(file_bytes)
        except Exception:
            exif_tags = {}

        meta_flags, meta_score = metadata_flags(exif_tags)

        # Suspicion score (0–100)
        suspicion_score = compute_suspicion_score(
            ela_mean, ela_std, freq_ratio, ghost_score, meta_score
        )

        # Heuristic label/reason
        label, reason = heuristic_classification(
            ela_mean,
            ela_std,
            freq_ratio,
            ghost_score,
            exif_tags,
            meta_flags,
            low_thr,
            high_thr,
        )

        # Color for heuristic label box + suspicion banding
        if suspicion_score < 30:
            color = "#16a34a"  # green
        elif suspicion_score < 60:
            color = "#f97316"  # orange
        else:
            color = "#dc2626"  # red

        st.markdown(
            f"""
            <div style="padding: 1rem; border-radius: 0.5rem; border: 1px solid {color}; margin-bottom: 0.5rem;">
                <span style="font-weight:600; color:{color};">Heuristic result: {label}</span><br/>
                <span style="font-size:0.9rem;">{reason}</span><br/>
                <span style="font-size:0.9rem; font-weight:600; color:{color};">
                    Suspicion score: {suspicion_score}/100
                </span><br/>
                <span style="font-size:0.8rem; color:#666;">
                (Score is a rough combination of ELA, frequency, JPEG ghosting and metadata cues. Not a proof.)
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Visual suspicion bar + metric
        col_score1, col_score2 = st.columns([3, 1])
        with col_score1:
            st.progress(suspicion_score / 100.0)
        with col_score2:
            st.metric("Suspicion score", f"{suspicion_score}/100")

        # Tabs for different views
        tab_names = ["Original", "ELA", "Metadata", "Stats"]
        if show_heatmap:
            tab_names.append("ELA heatmap")
        if show_noise:
            tab_names.append("Noise map")
        if show_freq:
            tab_names.append("Frequency spectrum")

        tabs = st.tabs(tab_names)

        # Fixed tabs
        t_original = tabs[0]
        t_ela = tabs[1]
        t_meta = tabs[2]
        t_stats = tabs[3]

        extra_index = 4

        with t_original:
            st.image(pil_img, caption="Original image", use_column_width=True)

        with t_ela:
            st.image(ela_img, caption="ELA image", use_column_width=True)
            st.caption(f"ELA JPEG quality used: **{ela_quality}**")
            ela_buffer = io.BytesIO()
            ela_img.save(ela_buffer, format="PNG")
            ela_buffer.seek(0)
            st.download_button(
                label="💾 Download ELA Image (PNG)",
                data=ela_buffer,
                file_name=f"{uploaded_file.name}_ela.png",
                mime="image/png",
            )

        with t_meta:
            if not exif_tags:
                st.info(
                    "No EXIF metadata found (common for screenshots, AI images, or some apps)."
                )
            else:
                key_fields = [
                    "Image Make",
                    "Image Model",
                    "EXIF DateTimeOriginal",
                    "Image Software",
                ]
                show = {k: exif_tags[k] for k in key_fields if k in exif_tags}

                if show:
                    st.write("**Key fields:**")
                    for k, v in show.items():
                        st.write(f"- **{k}**: {v}")

                if meta_flags:
                    st.write("**Metadata hints:**")
                    for fmsg in meta_flags:
                        st.write(f"- {fmsg}")

                with st.expander("Show all EXIF tags"):
                    for tag, val in exif_tags.items():
                        st.write(f"**{tag}**: {val}")

        with t_stats:
            st.write("**ELA statistics:**")
            st.write(f"- Mean intensity: **{ela_mean:.2f}**")
            st.write(f"- Std deviation: **{ela_std:.2f}**")

            st.write("**Frequency analysis:**")
            st.write(f"- Low/High frequency energy ratio: **{freq_ratio:.2f}**")

            st.write("**JPEG ghost analysis:**")
            st.write(
                f"- Ghost score (quality={ghost_quality}): **{ghost_score:.2f}** "
                "(higher → more recompression inconsistency)"
            )

            if meta_flags:
                st.write("**Metadata score:**")
                st.write(f"- Metadata suspicion score: **{meta_score}**")

            st.write("**Combined metric:**")
            st.write(f"- Suspicion score: **{suspicion_score}/100**")

        # Optional extra tabs
        if show_heatmap:
            with tabs[extra_index]:
                st.image(
                    heatmap_img,
                    caption="ELA heatmap (color-coded suspicious regions)",
                    use_column_width=True,
                )
                st.caption(
                    "Blue/green = low to moderate changes, red = stronger changes. "
                    "Look for localized red patches that don't match scene structure."
                )
            extra_index += 1

        if show_noise:
            with tabs[extra_index]:
                st.image(
                    noise_img,
                    caption="Noise map (difference from blurred image)",
                    use_column_width=True,
                )
                st.caption(
                    "Bright regions indicate strong local changes/edges/noise. "
                    "Can highlight pasted or over-sharpened areas."
                )
            extra_index += 1

        if show_freq:
            with tabs[extra_index]:
                st.image(
                    freq_img,
                    caption="Frequency spectrum (log magnitude)",
                    use_column_width=True,
                )
                st.caption(
                    "Centre = low frequencies (smooth regions), edges = high frequencies (detail/noise). "
                    "Some synthetic images show unusual or grid-like patterns here."
                )

        st.markdown("---")

        # Add row to CSV report
        report_rows.append(
            {
                "filename": uploaded_file.name,
                "ela_mean": f"{ela_mean:.4f}",
                "ela_std": f"{ela_std:.4f}",
                "freq_ratio": f"{freq_ratio:.4f}",
                "ghost_score": f"{ghost_score:.4f}",
                "heuristic_label": label,
                "meta_flags": " | ".join(meta_flags),
                "suspicion_score": f"{suspicion_score:.1f}",
            }
        )

    # CSV report download
    if report_rows:
        st.subheader("📄 Download analysis report (CSV)")
        csv_buffer = io.StringIO()
        writer = csv.DictWriter(
            csv_buffer,
            fieldnames=[
                "filename",
                "ela_mean",
                "ela_std",
                "freq_ratio",
                "ghost_score",
                "heuristic_label",
                "meta_flags",
                "suspicion_score",
            ],
        )
        writer.writeheader()
        for row in report_rows:
            writer.writerow(row)

        st.download_button(
            label="⬇️ Download CSV report",
            data=csv_buffer.getvalue(),
            file_name="fake_image_analysis_report.csv",
            mime="text/csv",
        )

# ---------- Part 2: Before vs After comparison ----------
st.markdown("---")
st.subheader("🔁 Before vs After comparison")

st.caption(
    "Use this section to compare two versions of the same scene (e.g. original vs edited). "
    "Both images will be aligned, and a difference view + ELA comparisons are shown."
)

col_ba1, col_ba2 = st.columns(2)
before_file = col_ba1.file_uploader(
    "Before image (original / earlier)", type=["jpg", "jpeg", "png"], key="before_img"
)
after_file = col_ba2.file_uploader(
    "After image (edited / later)", type=["jpg", "jpeg", "png"], key="after_img"
)

if before_file and after_file:
    # Load both images
    before_bytes = before_file.read()
    after_bytes = after_file.read()

    before_img = to_rgb(Image.open(io.BytesIO(before_bytes)))
    after_img = to_rgb(Image.open(io.BytesIO(after_bytes)))

    # Resize "after" to match "before" for fair diff
    after_resized = resize_to_match(before_img, after_img)

    # Direct pixel difference
    diff_img = ImageChops.difference(before_img, after_resized)
    diff_arr = np.array(diff_img.convert("L"), dtype=np.float32)
    diff_mean = float(diff_arr.mean())

    st.markdown("#### 🖼 Side-by-side view")

    c1, c2 = st.columns(2)
    with c1:
        st.image(before_img, caption="Before image", use_column_width=True)
    with c2:
        st.image(after_resized, caption="After image (aligned to Before)", use_column_width=True)

    st.markdown("#### 🔍 Difference map")
    st.image(diff_img, caption=f"Pixel difference (mean difference = {diff_mean:.2f})", use_column_width=True)
    st.caption(
        "Brighter areas = bigger change between the two images. "
        "Watch for localized bright patches where edits may have been made."
    )

    # ELA comparison
    st.markdown("#### 🕵️ ELA comparison (Before vs After)")
    before_ela = ela_image(before_img, quality=ela_quality)
    after_ela = ela_image(after_resized, quality=ela_quality)

    before_mean, before_std = ela_stats(before_ela)
    after_mean, after_std = ela_stats(after_ela)

    hc1, hc2 = st.columns(2)
    with hc1:
        st.image(before_ela, caption=f"Before ELA (mean={before_mean:.2f}, std={before_std:.2f})", use_column_width=True)
    with hc2:
        st.image(after_ela, caption=f"After ELA (mean={after_mean:.2f}, std={after_std:.2f})", use_column_width=True)

    st.caption(
        "If the 'After' image shows much higher ELA mean/std or more localized bright regions, "
        "it may have stronger or more localized edits than the 'Before'."
    )

st.subheader("⚠️ Disclaimer")
st.write(
    "- This tool is for **educational / exploratory** purposes.\n"
    "- Heuristics and the suspicion score can be **wrong** on both real and fake images.\n"
    "- For serious or legal cases, use professional forensic tools and experts."
)
