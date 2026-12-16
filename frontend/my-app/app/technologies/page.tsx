import { PageController } from "@/controllers/PageController";
import { TechnologiesView } from "@/views/TechnologiesView";

export default function TechnologiesPage() {
  const viewModel = PageController.getInstance().getTechnologiesViewModel();
  return <TechnologiesView content={viewModel} />;
}
