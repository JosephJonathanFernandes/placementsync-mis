import { useState } from "react";
import { Panel } from "@/components/Panel";
import { reportsService } from "@/services/api";

export function Reports() {
  const [generating, setGenerating] = useState<string | null>(null);
  const [downloadReady, setDownloadReady] = useState<{ url: string; name: string } | null>(null);

  const downloadBlob = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const generatePlacementReport = async () => {
    setGenerating("placement");
    try {
      const res = await reportsService.placement();
      const blob = res.data as Blob;
      downloadBlob(blob, "placement_report.pdf");
      setDownloadReady({ url: URL.createObjectURL(blob), name: "placement_report.pdf" });
    } catch (err: any) {
      alert("Failed to generate placement report: " + (err.response?.data?.detail || err.message));
    } finally {
      setGenerating(null);
    }
  };

  const generateCompanyReport = async (company: string) => {
    setGenerating(`company-${company}`);
    try {
      const res = await reportsService.company(company);
      const blob = res.data as Blob;
      downloadBlob(blob, `company_${company}_report.pdf`);
      setDownloadReady({ url: URL.createObjectURL(blob), name: `company_${company}_report.pdf` });
    } catch (err: any) {
      alert("Failed to generate company report: " + (err.response?.data?.detail || err.message));
    } finally {
      setGenerating(null);
    }
  };

  const generateBranchReport = async (branch: string) => {
    setGenerating(`branch-${branch}`);
    try {
      const res = await reportsService.branch(branch);
      const blob = res.data as Blob;
      downloadBlob(blob, `branch_${branch}_report.pdf`);
      setDownloadReady({ url: URL.createObjectURL(blob), name: `branch_${branch}_report.pdf` });
    } catch (err: any) {
      alert("Failed to generate branch report: " + (err.response?.data?.detail || err.message));
    } finally {
      setGenerating(null);
    }
  };

  return (
    <div className="page">
      <h1 className="text-2xl font-bold mb-6">Reports &amp; Export</h1>

      <Panel>
        <h2 className="text-lg font-semibold mb-4">Placement Register Report</h2>
        <p className="text-gray-500 text-sm mb-4">
          Generate a PDF report of all approved placement records with
          branch-wise and company-wise statistics.
        </p>
        <button
          onClick={generatePlacementReport}
          disabled={generating === "placement"}
          className="btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50"
        >
          {generating === "placement" ? "Generating…" : "Generate Placement Report PDF"}
        </button>
      </Panel>

      <div className="mt-6">
        <Panel>
          <h2 className="text-lg font-semibold mb-4">Company Report</h2>
          <p className="text-gray-500 text-sm mb-4">
            Generate a PDF report for a specific company showing all placed
            students with their details.
          </p>
          <div className="flex flex-col gap-2">
            <input
              id="company-name"
              className="input"
              placeholder="Enter company name (e.g. TechNova Solutions)"
            />
            <button
              onClick={() => {
                const name = (document.getElementById("company-name") as HTMLInputElement).value.trim();
                if (!name) return;
                generateCompanyReport(name);
              }}
              disabled={generating?.startsWith("company-")}
              className="btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50"
            >
              {generating?.startsWith("company-") ? "Generating…" : "Generate Report"}
            </button>
          </div>
        </Panel>
      </div>

      <div className="mt-6">
        <Panel>
          <h2 className="text-lg font-semibold mb-4">Branch Report</h2>
          <p className="text-gray-500 text-sm mb-4">
            Generate a PDF report for a specific academic branch showing all
            placed students.
          </p>
          <div className="flex flex-col gap-2">
            <input
              id="branch-name"
              className="input"
              placeholder="Enter branch (e.g. CSE, IT, ECE)"
            />
            <button
              onClick={() => {
                const name = (document.getElementById("branch-name") as HTMLInputElement).value.trim();
                if (!name) return;
                generateBranchReport(name);
              }}
              disabled={generating?.startsWith("branch-")}
              className="btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50"
            >
              {generating?.startsWith("branch-") ? "Generating…" : "Generate Report"}
            </button>
          </div>
        </Panel>
      </div>

      {downloadReady && (
        <Panel className="mt-6">
          <h2 className="text-lg font-semibold mb-4">Download Ready</h2>
          <div className="flex items-center gap-3">
            <a
              href={downloadReady.url}
              download={downloadReady.name}
              className="btn-primary px-4 py-2 text-sm font-semibold"
            >
              Download {downloadReady.name}
            </a>
            <button
              onClick={() => setDownloadReady(null)}
              className="btn-outline px-4 py-2 text-sm font-semibold"
            >
              Close
            </button>
          </div>
        </Panel>
      )}
    </div>
  );
}
