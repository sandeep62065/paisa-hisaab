"""Categories / श्रेणियाँ — add, edit, and activate/deactivate categories."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import db
import ui


def _apply_pending_resets() -> None:
    """Clear Add Category fields before widgets are instantiated."""
    if st.session_state.get("cat_flash_toast"):
        st.toast(st.session_state.pop("cat_flash_toast"), icon="✅")

    st.session_state.setdefault("cat_new_name", "")
    st.session_state.setdefault("cat_new_dir", "Both")
    st.session_state.setdefault("cat_clear_new", False)

    if st.session_state.get("cat_clear_new"):
        st.session_state["cat_new_name"] = ""
        st.session_state["cat_new_dir"] = "Both"
        st.session_state["cat_clear_new"] = False


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Categories / श्रेणियाँ",
        subtitle="Add or manage categories for In and Out entries | आया और गया की श्रेणियाँ संभालें",
        icon="🏷️",
        group="master",
    )

    # Add New Category
    with st.container(border=True):
        st.subheader("Add New Category / नई श्रेणी जोड़ें")
        c1, c2 = st.columns([2, 1])
        with c1:
            new_name = st.text_input(
                "Category Name * / श्रेणी का नाम",
                placeholder="e.g. Shop Rent / दुकान किराया",
                key="cat_new_name",
            )
        with c2:
            new_dir = st.selectbox(
                "Used For / किसके लिए",
                options=list(db.DIRECTION_TYPES),
                format_func=lambda d: {
                    "In": "In (आया)",
                    "Out": "Out (गया)",
                    "Both": "Both (दोनों)",
                }[d],
                key="cat_new_dir",
            )

        ui.mark_next_button("save")
        if st.button("Add Category / श्रेणी जोड़ें", type="primary", width="stretch"):
            try:
                created = db.create_category(name=new_name, direction_type=new_dir)
                st.session_state["cat_clear_new"] = True
                st.session_state["cat_flash_toast"] = f"Added: {created['name']}"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not add category")

    st.divider()

    show_inactive = st.checkbox(
        "Show Inactive Categories / निष्क्रिय श्रेणियाँ भी दिखाएं",
        value=False,
    )

    try:
        categories = db.fetch_categories(active_only=not show_inactive)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load categories")
        return

    if not categories:
        st.info("No categories found. / कोई श्रेणी नहीं मिली।")
        return

    df = pd.DataFrame(
        [
            {
                "Category Name / नाम": c["name"],
                "Direction / प्रकार": c.get("direction_type", "Both"),
                "Status / स्थिति": "Active" if c.get("is_active", True) else "Inactive",
                "Report Lock / लॉक": (
                    "Locked (Report)" if db.is_protected_category(c["name"]) else "-"
                ),
            }
            for c in categories
        ]
    )
    st.dataframe(
        ui.style_dataframe(df, direction_col="Direction / प्रकार", status_col="Status / स्थिति"),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    st.subheader("Edit or Deactivate Category / श्रेणी बदलें या निष्क्रिय करें")

    cat_map = {c["id"]: c for c in categories}
    cat_labels = {
        c["id"]: f"{c['name']} ({c.get('direction_type', 'Both')})"
        + ("" if c.get("is_active", True) else " [Inactive]")
        for c in categories
    }
    selected_id = st.selectbox(
        "Select Category / श्रेणी चुनें",
        options=list(cat_map.keys()),
        format_func=lambda cid: cat_labels.get(cid, ""),
        key="cat_edit_select",
    )
    category = cat_map[selected_id]
    is_protected = db.is_protected_category(category.get("name"))

    if is_protected:
        st.info(
            "This category is used in Khata / Counter Nikasi / Purana Hisaab reports, "
            "so its name, direction, and active status cannot be changed or deactivated. / "
            "यह श्रेणी रिपोर्ट में उपयोग होती है, इसलिए इसका नाम या स्थिति बदली नहीं जा सकती।"
        )

    ec1, ec2 = st.columns([2, 1])
    with ec1:
        edit_name = st.text_input(
            "Category Name * / नाम",
            value=category["name"],
            disabled=is_protected,
            key=f"cat_edit_{selected_id}_name",
        )
    with ec2:
        cur_dir = category.get("direction_type", "Both")
        dir_idx = (
            list(db.DIRECTION_TYPES).index(cur_dir)
            if cur_dir in db.DIRECTION_TYPES
            else 2
        )
        edit_dir = st.selectbox(
            "Used For / किसके लिए",
            options=list(db.DIRECTION_TYPES),
            index=dir_idx,
            disabled=is_protected,
            key=f"cat_edit_{selected_id}_dir",
        )

    is_active_now = bool(category.get("is_active", True))
    edit_active = st.checkbox(
        "Active (uncheck to deactivate) / सक्रिय",
        value=is_active_now,
        disabled=is_protected,
        key=f"cat_edit_{selected_id}_active",
    )

    b_col1, b_col2 = st.columns(2)
    with b_col1:
        ui.mark_next_button("save")
        if st.button(
            "Save Changes / बदलाव सेव करें",
            type="primary",
            disabled=is_protected,
            width="stretch",
            key=f"cat_save_{selected_id}",
        ):
            try:
                db.update_category(
                    category_id=selected_id,
                    name=edit_name,
                    direction_type=edit_dir,
                    is_active=edit_active,
                )
                st.session_state["cat_flash_toast"] = "Category updated! / श्रेणी अपडेट हो गई!"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not update category")
    with b_col2:
        toggle_label = (
            "Deactivate / निष्क्रिय करें"
            if is_active_now
            else "Activate / सक्रिय करें"
        )
        if st.button(
            toggle_label,
            type="secondary",
            disabled=is_protected and is_active_now,
            width="stretch",
            key=f"cat_toggle_{selected_id}",
        ):
            try:
                db.set_category_active(selected_id, not is_active_now)
                st.session_state["cat_flash_toast"] = (
                    "Category deactivated." if is_active_now else "Category activated."
                )
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not change status")


main()
