import { Link } from "react-router-dom";

const PortalFooter = () => {
  return (
    <footer className="portal-header py-4 px-6 mt-auto">
      <div className="max-w-7xl mx-auto text-center text-sm">
        <p className="text-white">&copy; 2026 NMIMS University. All Rights Reserved.</p>
        <p className="mt-1">
          <Link to="/terms" className="text-gray-300 hover:text-white hover:underline">
            Terms &amp; Conditions
          </Link>
        </p>
      </div>
    </footer>
  );
};

export default PortalFooter;
