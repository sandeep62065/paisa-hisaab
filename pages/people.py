"""People / लोग — add, edit, and activate/deactivate people."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import db
import ui


def _apply_pending_resets() -> None:
    """Clear Add Person fields before widgets are instantiated."""
    if st.session_state.get("ppl_flash_toast"):
        st.toast(st.session_state.pop("ppl_flash_toast"), icon="✅")

    st.session_state.setdefault("ppl_new_name", "")
    st.session_state.setdefault("ppl_new_mobile", "")
    st.session_state.setdefault("ppl_new_type", "Other")
    st.session_state.setdefault("ppl_clear_new", False)

    if st.session_state.get("ppl_clear_new"):
        st.session_state["ppl_new_name"] = ""
        st.session_state["ppl_new_mobile"] = ""
        st.session_state["ppl_new_type"] = "Other"
        st.session_state["ppl_clear_new"] = False


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="People / लोग",
        subtitle="Manage Staff, Family, Party, Friends & Others | स्टाफ, परिवार, पार्टी आदि जोड़ें",
        icon="👥",
        group="master",
    )

    # Add New Person
    with st.container(border=True):
        st.subheader("Add New Person / नया व्यक्ति जोड़ें")
        c1, c2, c3 = st.columns([2, 1.5, 1.5])
        with c1:
            new_name = st.text_input(
                "Name * / नाम",
                placeholder="e.g. Suresh Verma",
                key="ppl_new_name",
            )
        with c2:
            new_mobile = st.text_input(
                "Mobile / मोबाइल",
                placeholder="Optional",
                key="ppl_new_mobile",
            )
        with c3:
            new_type = st.selectbox(
                "Type / प्रकार",
                options=list(db.PERSON_TYPES),
                key="ppl_new_type",
            )

        ui.mark_next_button("save")
        if st.button("Add Person / जोड़ें", type="primary", width="stretch"):
            try:
                created = db.create_person(
                    name=new_name,
                    mobile=new_mobile,
                    person_type=new_type,
                )
                st.session_state["ppl_clear_new"] = True
                st.session_state["ppl_flash_toast"] = f"Added: {created['name']}"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not add person")

    st.divider()

    show_inactive = st.checkbox(
        "Show Inactive People / निष्क्रिय लोग भी दिखाएं",
        value=False,
    )

    try:
        people = db.fetch_people(active_only=not show_inactive)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load people")
        return

    if not people:
        st.info("No people found yet. Add someone above! / अभी कोई व्यक्ति नहीं है।")
        return

    df = pd.DataFrame(
        [
            {
                "Name / नाम": p["name"],
                "Mobile / मोबाइल": p.get("mobile") or "-",
                "Type / प्रकार": p.get("person_type", "Other"),
                "Status / स्थिति": "Active" if p.get("is_active", True) else "Inactive",
            }
            for p in people
        ]
    )
    st.dataframe(
        ui.style_dataframe(df, status_col="Status / स्थिति"),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    st.subheader("Edit or Deactivate Person / नाम बदलें या निष्क्रिय करें")

    person_map = {p["id"]: p for p in people}
    person_labels = {
        p["id"]: f"{p['name']} ({p.get('person_type', 'Other')})"
        + ("" if p.get("is_active", True) else " [Inactive]")
        for p in people
    }
    selected_id = st.selectbox(
        "Select Person / व्यक्ति चुनें",
        options=list(person_map.keys()),
        format_func=lambda pid: person_labels.get(pid, ""),
        key="ppl_edit_select",
    )
    person = person_map[selected_id]

    ec1, ec2, ec3 = st.columns([2, 1.5, 1.5])
    with ec1:
        edit_name = st.text_input(
            "Name * / नाम",
            value=person["name"],
            key=f"ppl_edit_{selected_id}_name",
        )
    with ec2:
        edit_mobile = st.text_input(
            "Mobile / मोबाइल",
            value=person.get("mobile") or "",
            key=f"ppl_edit_{selected_id}_mobile",
        )
    with ec3:
        cur_type = person.get("person_type", "Other")
        type_idx = (
            list(db.PERSON_TYPES).index(cur_type)
            if cur_type in db.PERSON_TYPES
            else len(db.PERSON_TYPES) - 1
        )
        edit_type = st.selectbox(
            "Type / प्रकार",
            options=list(db.PERSON_TYPES),
            index=type_idx,
            key=f"ppl_edit_{selected_id}_type",
        )

    is_active_now = bool(person.get("is_active", True))
    edit_active = st.checkbox(
        "Active (uncheck to deactivate) / सक्रिय",
        value=is_active_now,
        key=f"ppl_edit_{selected_id}_active",
    )

    b_col1, b_col2 = st.columns(2)
    with b_col1:
        ui.mark_next_button("save")
        if st.button(
            "Save Changes / बदलाव सेव करें",
            type="primary",
            width="stretch",
            key=f"ppl_save_{selected_id}",
        ):
            try:
                db.update_person(
                    person_id=selected_id,
                    name=edit_name,
                    mobile=edit_mobile,
                    person_type=edit_type,
                    is_active=edit_active,
                )
                st.session_state["ppl_flash_toast"] = "Person updated! / जानकारी अपडेट हो गई!"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not update person")
    with b_col2:
        toggle_label = (
            "Deactivate / निष्क्रिय करें"
            if is_active_now
            else "Activate / सक्रिय करें"
        )
        if st.button(
            toggle_label,
            type="secondary",
            width="stretch",
            key=f"ppl_toggle_{selected_id}",
        ):
            try:
                db.set_person_active(selected_id, not is_active_now)
                st.session_state["ppl_flash_toast"] = (
                    "Person deactivated." if is_active_now else "Person activated."
                )
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not change status")


main()
