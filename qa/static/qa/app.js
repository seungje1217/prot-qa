// 이미지 붙여넣기·끌어놓기: 고른 파일을 form 의 파일 입력에 모은다
document.querySelectorAll("[data-images]").forEach(box => {
  const input = box.querySelector("input[type=file]"), thumbs = box.querySelector(".thumbs");
  const dt = new DataTransfer();
  const add = files => {
    [...files].filter(f => f.type.startsWith("image/")).forEach(f => dt.items.add(f));
    input.files = dt.files;
    thumbs.innerHTML = "";
    [...dt.files].forEach(f => { const i = new Image(); i.src = URL.createObjectURL(f); thumbs.append(i); });
  };
  input.addEventListener("change", () => { [...input.files].forEach(f => { if (![...dt.files].includes(f)) dt.items.add(f); }); add([]); });
  const drop = box.querySelector(".drop");
  drop.addEventListener("click", () => input.click());
  ["dragover", "dragenter"].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(e => drop.addEventListener(e, () => drop.classList.remove("over")));
  drop.addEventListener("drop", ev => { ev.preventDefault(); add(ev.dataTransfer.files); });
  box.closest("form").addEventListener("paste", ev => add([...ev.clipboardData.files]));
});
document.querySelectorAll("form[data-confirm]").forEach(f =>
  f.addEventListener("submit", e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
// 일정 폼: 종일 토글, 색상 고르기, 미리보기
const ef = document.getElementById("event-form");
if (ef) {
  const $ = n => ef.elements[n], pv = document.getElementById("pv");
  const sync = () => {
    ef.querySelectorAll(".timeonly").forEach(e => e.style.display = $("all_day").checked ? "none" : "");
    pv.textContent = $("title").value || "새 프로젝트 일정";
    pv.style.background = $("color").value;
  };
  ef.addEventListener("input", sync);
  ef.querySelectorAll("[data-color]").forEach(b => b.addEventListener("click", () => { $("color").value = b.dataset.color; sync(); }));
  $("start_date").addEventListener("change", () => { if (!$("end_date").value || $("end_date").value < $("start_date").value) $("end_date").value = $("start_date").value; });
  sync();
}
