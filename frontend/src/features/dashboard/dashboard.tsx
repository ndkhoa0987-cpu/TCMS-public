import { CalendarDays, CalendarRange, ChevronLeft, ChevronRight, CircleAlert, Clock3, RotateCw } from "lucide-react";
import { useSearchParams } from "react-router";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { statusMessage, useSystemStatus } from "@/lib/api";
import { dateKey, fullDate, parseDateKey, shiftDays, vietnamToday, weekday, weekdayShort, weekStart } from "@/lib/calendar";

function ScheduleState() {
  const query = useSystemStatus();

  if (query.isPending) {
    return (
      <div className="calendar-state" role="status">
        <span className="sr-only">Đang tải lịch tuần</span>
        <div className="state-skeleton" aria-hidden="true">
          <span /><span /><span />
        </div>
      </div>
    );
  }
  if (query.isError) {
    return (
      <div className="calendar-state">
        <div role="alert" className="state-message">
          <span className="state-icon state-icon-error"><CircleAlert aria-hidden="true" size={24} /></span>
          <h3>Không tải được lịch</h3>
          <p>{statusMessage(query.error)}</p>
        </div>
        <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>
          <RotateCw aria-hidden="true" />
          {query.isFetching ? "Đang thử lại" : "Thử lại"}
        </Button>
      </div>
    );
  }
  return (
    <div className="calendar-state">
      <div className="state-message">
        <span className="state-icon"><CalendarDays aria-hidden="true" size={25} strokeWidth={1.6} /></span>
        <h3>Chưa có dữ liệu lịch để hiển thị</h3>
        <p>Dữ liệu buổi học sẽ xuất hiện khi phân hệ lịch được kết nối.</p>
      </div>
    </div>
  );
}

export function Dashboard() {
  const [params, setParams] = useSearchParams();
  const today = vietnamToday();
  const selected = parseDateKey(params.get("date")) ?? today;
  const monday = weekStart(selected);
  const dates = weekdayShort.map((_, offset) => shiftDays(monday, offset));
  const todayKey = dateKey(today);
  const selectedKey = dateKey(selected);
  const selectDate = (date: Date) => setParams({ date: dateKey(date) });

  return (
    <>
      <div className="page-heading">
        <h1>Tổng quan</h1>
        <p><span aria-hidden="true" />{weekday(today)}, {fullDate(today)}</p>
      </div>
      <div className="dashboard-grid">
        <Card aria-labelledby="week-title" className="week-card">
          <div className="calendar-toolbar">
            <div className="calendar-title">
              <span className="section-icon"><CalendarRange aria-hidden="true" size={21} /></span>
              <div>
                <h2 id="week-title">Lịch tuần</h2>
                <p data-testid="week-range">{fullDate(monday)} – {fullDate(dates[6])}</p>
              </div>
            </div>
            <div className="calendar-controls">
              <Button variant="outline" size="icon" aria-label="Tuần trước" onClick={() => selectDate(shiftDays(selected, -7))}>
                <ChevronLeft aria-hidden="true" />
              </Button>
              <Button variant="outline" onClick={() => selectDate(today)}>Hôm nay</Button>
              <Button variant="outline" size="icon" aria-label="Tuần sau" onClick={() => selectDate(shiftDays(selected, 7))}>
                <ChevronRight aria-hidden="true" />
              </Button>
            </div>
          </div>

          <div className="week-days" role="group" aria-label="Chọn ngày trong tuần">
            {dates.map((date, index) => {
              const key = dateKey(date);
              return (
                <button
                  type="button"
                  className="day-button"
                  key={key}
                  aria-label={`${weekday(date)}, ${fullDate(date)}`}
                  aria-pressed={key === selectedKey}
                  aria-current={key === todayKey ? "date" : undefined}
                  onClick={() => selectDate(date)}
                >
                  <span>{weekdayShort[index]}</span>
                  <strong>{String(date.getUTCDate()).padStart(2, "0")}</strong>
                </button>
              );
            })}
          </div>

          <div className="calendar-body">
            <div className="calendar-guides" aria-hidden="true">
              {dates.map((date) => <span key={dateKey(date)} data-active={dateKey(date) === selectedKey} />)}
            </div>
            <p className="mobile-selected-day">{weekday(selected)}, {fullDate(selected)}</p>
            <ScheduleState />
          </div>

          <div className="calendar-footer"><Clock3 aria-hidden="true" size={14} /> Giờ Việt Nam (UTC+7)</div>
        </Card>

        <Card aria-labelledby="date-title" className="date-card">
          <div className="date-card-heading">
            <span className="section-icon"><CalendarDays aria-hidden="true" size={20} /></span>
            <h2 id="date-title">Ngày đang xem</h2>
          </div>
          <div className="date-summary">
            <span>{weekday(selected)}</span>
            <time dateTime={selectedKey}>{String(selected.getUTCDate()).padStart(2, "0")}</time>
            <span>Tháng {selected.getUTCMonth() + 1}, {selected.getUTCFullYear()}</span>
          </div>
        </Card>
      </div>
    </>
  );
}
