import { PageController } from "@/controllers/PageController";
import { AboutView } from "@/views/AboutView";

export default function AboutPage() {
  const viewModel = PageController.getInstance().getAboutViewModel();
  return <AboutView content={viewModel} />;
}
